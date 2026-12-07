"""Derive the Academy variant without changing the general-purpose templates."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[1]
core = (root / 'infra/cloud.yml').read_text(encoding='utf-8')
core = core.replace('  ProjectName:\n', '  LabRoleArn:\n    Type: String\n    AllowedPattern: "arn:aws:iam::[0-9]{12}:role/LabRole"\n  ProjectName:\n', 1)
core = core.replace('Default: barberia-eft', 'Default: barberia-eft-academy')
core = re.sub(r'  LambdaRole:\n.*?(?=  ProcessCita:)', '', core, flags=re.S)
core = re.sub(r'  NodeRole:\n.*?(?=  QueueTlsPolicy:)', '', core, flags=re.S)
core = re.sub(r'  InstanceProfile:\n.*?(?=  DeadLetterQueueUrl:)', '', core, flags=re.S)
core = core.replace('!GetAtt LambdaRole.Arn', '!Ref LabRoleArn')
core = core.replace('DeletionPolicy: Retain', 'DeletionPolicy: Delete').replace('UpdateReplacePolicy: Retain', 'UpdateReplacePolicy: Delete')
core = core.replace('DeletionProtectionEnabled: true', 'DeletionProtectionEnabled: false').replace('PointInTimeRecoveryEnabled: true', 'PointInTimeRecoveryEnabled: false')
core = core.replace('Resources:\n', '''Resources:
  Artifacts:
    Type: AWS::S3::Bucket
    Properties:
      PublicAccessBlockConfiguration:
        BlockPublicAcls: true
        BlockPublicPolicy: true
        IgnorePublicAcls: true
        RestrictPublicBuckets: true
      BucketEncryption:
        ServerSideEncryptionConfiguration:
          - ServerSideEncryptionByDefault:
              SSEAlgorithm: AES256
      LifecycleConfiguration:
        Rules:
          - Id: ExpireTemporaryArtifacts
            Status: Enabled
            ExpirationInDays: 1
      Tags:
        - Key: Project
          Value: barberia-eft-academy
  ArtifactsTls:
    Type: AWS::S3::BucketPolicy
    Properties:
      Bucket: !Ref Artifacts
      PolicyDocument:
        Version: '2012-10-17'
        Statement:
          - Effect: Deny
            Principal: '*'
            Action: 's3:*'
            Resource: [!GetAtt Artifacts.Arn, !Sub '${Artifacts.Arn}/*']
            Condition:
              Bool:
                aws:SecureTransport: 'false'
''', 1)
core = core.replace('Outputs:\n', 'Outputs:\n  ArtifactBucket:\n    Value: !Ref Artifacts\n', 1)
(root / 'infra/academy-cloud.yml').write_text(core, encoding='utf-8')
compute = (root / 'infra/compute.yml').read_text(encoding='utf-8')
compute = re.sub(r'  AdminCidr:\n.*?(?=  InstanceProfileName:)', '', compute, flags=re.S)
compute = compute.replace('    Description: Output InstanceProfile del stack infra/cloud.yml.', '    Default: LabInstanceProfile\n    AllowedValues: [LabInstanceProfile]')
compute = re.sub(r'      SecurityGroupIngress:\n.*?(?=      SecurityGroupEgress:)', '', compute, flags=re.S)
compute = compute.replace('        KeyName: !Ref KeyName\n', '')
compute = compute.replace('DeleteOnTermination: false', 'DeleteOnTermination: true')
compute = compute.replace('SSH restringido; trafico Swarm solo entre miembros; sin APIs publicas', 'Solo trafico Swarm entre miembros; administracion SSM sin ingreso publico')
compute = compute.replace('Description: \'Barberia EFT - dos nodos EC2 Swarm. Preparado, NO desplegar sin autorizacion de gasto.\'', "Description: 'Barberia Academy - dos EC2 temporales, LabInstanceProfile, SSM, apagado a 3 horas'")
compute = compute.replace('            dnf install', '''            # Timer installed before packages: limits compute time even if bootstrap fails.
            cat > /etc/systemd/system/barberia-autostop.service <<'EOF'
            [Unit]
            Description=Barberia Academy budget shutdown
            [Service]
            Type=oneshot
            ExecStart=/usr/sbin/shutdown -h now
            EOF
            cat > /etc/systemd/system/barberia-autostop.timer <<'EOF'
            [Unit]
            Description=Stop Academy instance after three hours per boot
            [Timer]
            OnBootSec=3h
            Unit=barberia-autostop.service
            [Install]
            WantedBy=timers.target
            EOF
            systemctl daemon-reload
            systemctl enable --now barberia-autostop.timer
            dnf install''')
(root / 'infra/academy-compute.yml').write_text(compute, encoding='utf-8')
