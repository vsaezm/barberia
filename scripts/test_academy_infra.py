"""Regression checks for the real SQS failure and Academy exposure constraints."""
from pathlib import Path
import unittest
import yaml

class Loader(yaml.SafeLoader):
    pass
Loader.add_multi_constructor('!', lambda loader, tag, node: {tag: loader.construct_scalar(node)})
ROOT = Path(__file__).resolve().parents[1]

class AcademyInfrastructure(unittest.TestCase):
    def load(self, name):
        return yaml.load((ROOT / 'infra' / name).read_text(encoding='utf-8'), Loader=Loader)

    def test_sqs_one_resource_per_statement(self):
        for name in ('cloud.yml', 'academy-cloud.yml'):
            policies = [r for r in self.load(name)['Resources'].values() if r['Type'] == 'AWS::SQS::QueuePolicy']
            self.assertEqual(2, len(policies))
            for policy in policies:
                self.assertEqual(1, len(policy['Properties']['Queues']))
                for statement in policy['Properties']['PolicyDocument']['Statement']:
                    self.assertNotIsInstance(statement['Resource'], list)

    def test_no_new_iam_in_academy(self):
        for name in ('academy-cloud.yml', 'academy-compute.yml'):
            self.assertFalse(any(r['Type'].startswith('AWS::IAM::') for r in self.load(name)['Resources'].values()))

    def test_no_public_ingress_and_budget_shutdown(self):
        resources = self.load('academy-compute.yml')['Resources']
        self.assertNotIn('SecurityGroupIngress', resources['SwarmSecurityGroup']['Properties'])
        for r in resources.values():
            if r['Type'] == 'AWS::EC2::SecurityGroupIngress':
                self.assertEqual({'Ref': 'SwarmSecurityGroup'}, r['Properties']['SourceSecurityGroupId'])
                self.assertNotIn('CidrIp', r['Properties'])
        launch = resources['NodeLaunchTemplate']['Properties']['LaunchTemplateData']
        self.assertEqual('standard', launch['CreditSpecification']['CpuCredits'])
        self.assertTrue(launch['BlockDeviceMappings'][0]['Ebs']['DeleteOnTermination'])
        self.assertIn('OnBootSec=3h', launch['UserData']['Fn::Base64'])
        self.assertEqual('required', launch['MetadataOptions']['HttpTokens'])

if __name__ == '__main__':
    unittest.main()
