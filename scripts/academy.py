"""Bounded Academy operations. AWS credentials stay in the CLI provider chain.

Every local AWS call uses the explicitly authorized profile/region/account.
Remote instances use their existing LabInstanceProfile; no access keys are copied.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ACCOUNT = '214325065388'
PROFILE = 'barberia-academy'
REGION = 'us-east-1'
PREFIX = 'barberia-eft-academy'
EVIDENCE = ROOT / 'docs/evidencias/academy'
EVIDENCE.mkdir(parents=True, exist_ok=True)

def aws(*args):
    env = dict(os.environ, AWS_PAGER='', PYTHONUTF8='1')
    # Never let ambient credentials silently override the authorized profile.
    for name in ('AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_SESSION_TOKEN'):
        env.pop(name, None)
    proc = subprocess.run(['aws', *args, '--profile', PROFILE, '--region', REGION,
                           '--output', 'json'], capture_output=True, text=True, env=env)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip())
    return json.loads(proc.stdout) if proc.stdout.strip() else {}

def save(name, value):
    (EVIDENCE / (name + '.json')).write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')

def stack(kind):
    data = aws('cloudformation', 'describe-stacks', '--stack-name', PREFIX + '-' + kind)['Stacks'][0]
    if not any(t['Key'] == 'Project' and t['Value'] == PREFIX for t in data.get('Tags', [])):
        raise RuntimeError('Refusing stack without project ownership tag')
    return data

def outputs(kind):
    return {v['OutputKey']: v['OutputValue'] for v in stack(kind).get('Outputs', [])}

def create(kind):
    name = PREFIX + '-' + kind
    existing = aws('cloudformation', 'list-stacks')['StackSummaries']
    if any(s['StackName'] == name and s['StackStatus'] != 'DELETE_COMPLETE' for s in existing):
        print(json.dumps({'existing': name, 'status': stack(kind)['StackStatus']}))
        return
    params = ({'LabRoleArn': f'arn:aws:iam::{ACCOUNT}:role/LabRole'} if kind == 'cloud' else {
        'VpcId': 'vpc-0fd8d4d9e4e4a7c5d',
        'ManagerSubnetId': 'subnet-096daa978490d0e2f',
        'WorkerSubnetId': 'subnet-096daa978490d0e2f',
        'InstanceProfileName': 'LabInstanceProfile'})
    template = (ROOT / f'infra/academy-{kind}.yml').as_uri()
    # AWS CLI file:// expects a filesystem path, not a file:/// URI on Windows.
    template = 'file://' + str(ROOT / f'infra/academy-{kind}.yml')
    validation = aws('cloudformation', 'validate-template', '--template-body', template)
    save(kind + '-validation', validation)
    result = aws('cloudformation', 'create-stack', '--stack-name', name,
                 '--template-body', template, '--parameters', json.dumps([
                     {'ParameterKey': k, 'ParameterValue': v} for k, v in params.items()]),
                 '--tags', json.dumps([{'Key': 'Project', 'Value': PREFIX}]),
                 '--on-failure', 'DELETE')
    save(kind + '-create', result)
    print(json.dumps(result))

def remote(node, script):
    ids = outputs('compute')
    instance = ids[node.capitalize() + 'InstanceId']
    command = aws('ssm', 'send-command', '--instance-ids', instance,
                  '--document-name', 'AWS-RunShellScript', '--timeout-seconds', '600',
                  '--parameters', json.dumps({'commands': ['set -eu\n' + script], 'executionTimeout': ['1200']}),
                  '--comment', 'Barberia EFT authorized integration')['Command']['CommandId']
    print(json.dumps({'commandId': command, 'node': node}), flush=True)
    for _ in range(240):
        time.sleep(5)
        try:
            result = aws('ssm', 'get-command-invocation', '--command-id', command, '--instance-id', instance)
        except RuntimeError as exc:
            if 'InvocationDoesNotExist' in str(exc):
                continue
            raise
        if result['Status'] not in ('Pending', 'InProgress', 'Delayed'):
            safe = {k: result.get(k) for k in ('CommandId', 'InstanceId', 'Status', 'ResponseCode',
                     'ExecutionStartDateTime', 'ExecutionEndDateTime', 'StandardOutputContent', 'StandardErrorContent')}
            save('ssm-' + command, safe)
            print(json.dumps(safe))
            if result['Status'] != 'Success':
                raise RuntimeError('Remote command failed; see saved evidence')
            return safe
    raise TimeoutError('SSM command still pending; inspect command before resubmitting')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['create', 'status', 'remote', 'upload', 'stop', 'delete'])
    parser.add_argument('target', nargs='?', default='cloud')
    parser.add_argument('file', nargs='?')
    args = parser.parse_args()
    identity = aws('sts', 'get-caller-identity')
    assert identity['Account'] == ACCOUNT, 'Unauthorized AWS account'
    if args.action == 'create':
        assert args.target in ('cloud', 'compute')
        create(args.target)
    elif args.action == 'status':
        for kind in ('cloud', 'compute'):
            try:
                s = stack(kind)
                save(kind + '-state', s)
                print(json.dumps({'stack': kind, 'status': s['StackStatus'], 'outputs': s.get('Outputs')}))
                if s['StackStatus'] != 'CREATE_COMPLETE':
                    events = aws('cloudformation', 'describe-stack-events', '--stack-name', PREFIX + '-' + kind)
                    events = [{k: e.get(k) for k in ('LogicalResourceId', 'ResourceType', 'Timestamp', 'ResourceStatus', 'ResourceStatusReason')} for e in events['StackEvents']]
                    save(kind + '-events', events)
                    print(json.dumps(events[:4]))
            except RuntimeError as exc:
                print(str(exc))
    elif args.action == 'remote':
        remote(args.target, Path(args.file).read_text(encoding='utf-8'))
    elif args.action == 'upload':
        bucket = outputs('cloud')['ArtifactBucket']
        aws('s3', 'cp', args.target, 's3://' + bucket + '/' + args.file, '--only-show-errors')
        print('Uploaded project artifact: ' + args.file)
    elif args.action == 'stop':
        o = outputs('compute')
        result = aws('ec2', 'stop-instances', '--instance-ids', o['ManagerInstanceId'], o['WorkerInstanceId'])
        save('stop', {'requestedAtUtc': datetime.now(timezone.utc).isoformat(), 'response': result})
        print(json.dumps(result))
    elif args.action == 'delete':
        assert args.target in ('cloud', 'compute')
        s = stack(args.target)
        if args.target == 'cloud':
            bucket = outputs('cloud')['ArtifactBucket']
            aws('s3', 'rm', 's3://' + bucket, '--recursive', '--only-show-errors')
        aws('cloudformation', 'delete-stack', '--stack-name', s['StackId'])
        save(args.target + '-delete-request', {'requestedAtUtc': datetime.now(timezone.utc).isoformat(), 'stackId': s['StackId']})
        print('Deletion requested only for owned stack ' + s['StackName'])

if __name__ == '__main__':
    main()
