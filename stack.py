"""Render a self-contained development CloudFormation template to stdout."""
from pathlib import Path
import json

ROOT = Path(__file__).parent / "src"


def build():
    # Inline the two small modules so deployments require no artifact bucket.
    code = "\n".join(
        line for module in ("relief.py", "store.py", "handler.py")
        for line in (ROOT / module).read_text().splitlines()
        if line not in ("from .relief import Relief", "from .store import Store")
    )
    logs = {"Fn::GetAtt": ["Logs", "Arn"]}
    return {
        "AWSTemplateFormatVersion": "2010-09-09",
        "Description": "BlanketConnect private development command processor",
        "Resources": {
            "Records": {
                "Type": "AWS::DynamoDB::Table",
                "DeletionPolicy": "Retain",
                "UpdateReplacePolicy": "Retain",
                "Properties": {
                    "BillingMode": "PAY_PER_REQUEST",
                    "AttributeDefinitions": [{"AttributeName": "pk", "AttributeType": "S"}],
                    "KeySchema": [{"AttributeName": "pk", "KeyType": "HASH"}],
                },
            },
            "Logs": {"Type": "AWS::Logs::LogGroup", "Properties": {
                "LogGroupName": {"Fn::Sub": "/aws/lambda/${AWS::StackName}-commands"},
                "RetentionInDays": 7}},
            "Role": {"Type": "AWS::IAM::Role", "Properties": {
                "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [{
                    "Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"},
                    "Action": "sts:AssumeRole"}]},
                "Policies": [{"PolicyName": "ReliefCommands", "PolicyDocument": {
                    "Version": "2012-10-17", "Statement": [
                        {"Effect": "Allow", "Action": ["dynamodb:GetItem", "dynamodb:PutItem"],
                         "Resource": {"Fn::GetAtt": ["Records", "Arn"]}},
                        {"Effect": "Allow", "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
                         "Resource": logs}
                    ]}}]}},
            "Commands": {"Type": "AWS::Lambda::Function", "DependsOn": "Logs",
                         "Properties": {
                             "FunctionName": {"Fn::Sub": "${AWS::StackName}-commands"},
                             "Handler": "index.handler", "Runtime": "python3.12",
                             "Role": {"Fn::GetAtt": ["Role", "Arn"]},
                             "Timeout": 20, "MemorySize": 256,
                             "Environment": {"Variables": {"TABLE": {"Ref": "Records"}}},
                             "Code": {"ZipFile": code}}},
        },
        "Outputs": {"TableName": {"Value": {"Ref": "Records"}},
                    "CommandFunction": {"Value": {"Ref": "Commands"}}},
    }


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
