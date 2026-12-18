"""Render a self-contained development CloudFormation template to stdout."""
from pathlib import Path
import json

ROOT = Path(__file__).parent / "src"


def workflow():
    return {
        "StartAt": "CheckDelivery", "TimeoutSeconds": 86400,
        "States": {
            "CheckDelivery": {
                "Type": "Task", "Resource": {"Fn::GetAtt": ["Commands", "Arn"]},
                "Parameters": {"operation": "delivery", "action": "tick",
                               "job_id.$": "$.job_id", "candidates.$": "$.candidates"},
                "TimeoutSeconds": 30, "ResultPath": "$.check",
                "Retry": [{"ErrorEquals": ["States.ALL"], "IntervalSeconds": 2,
                           "BackoffRate": 2, "MaxAttempts": 3}],
                "Next": "Decide"},
            "Decide": {"Type": "Choice", "Choices": [
                {"Variable": "$.check.accepted", "BooleanEquals": False, "Next": "Rejected"},
                {"Variable": "$.check.result.status", "StringEquals": "escalated",
                 "Next": "CoordinatorReview"},
                {"Variable": "$.check.result.review", "IsNull": False, "Next": "CoordinatorReview"},
                {"Variable": "$.check.result.status", "StringEquals": "verified", "Next": "Verified"},
                {"Variable": "$.check.result.status", "StringEquals": "cancelled", "Next": "Cancelled"},
            ], "Default": "WaitForReply"},
            "WaitForReply": {"Type": "Wait", "Seconds": 60, "Next": "CheckDelivery"},
            "Rejected": {"Type": "Fail", "Error": "DeliveryCommandRejected"},
            "CoordinatorReview": {"Type": "Fail", "Error": "CoordinatorReviewRequired"},
            "Verified": {"Type": "Succeed"},
            "Cancelled": {"Type": "Succeed"},
        },
    }


def build():
    # Inline the modules so deployments require no artifact bucket.
    code = "\n".join(
        line for module in ("relief.py", "store.py", "delivery.py", "handler.py")
        for line in (ROOT / module).read_text().splitlines()
        if not line.startswith("from .")
    )
    logs = {"Fn::GetAtt": ["Logs", "Arn"]}
    return {
        "AWSTemplateFormatVersion": "2010-09-09",
        "Description": "BlanketConnect private development command processor",
        "Resources": {
            "VoiceDeadLetters": {"Type": "AWS::SQS::Queue", "Properties": {
                "SqsManagedSseEnabled": True, "MessageRetentionPeriod": 86400}},
            "VoiceChecks": {"Type": "AWS::SQS::Queue", "Properties": {
                "SqsManagedSseEnabled": True, "MessageRetentionPeriod": 3600,
                "VisibilityTimeout": 360, "RedrivePolicy": {
                    "deadLetterTargetArn": {"Fn::GetAtt": ["VoiceDeadLetters", "Arn"]},
                    "maxReceiveCount": 4}}},
            "VoiceMedia": {"Type": "AWS::S3::Bucket", "DeletionPolicy": "Retain",
                           "UpdateReplacePolicy": "Retain", "Properties": {
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True, "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True, "RestrictPublicBuckets": True},
                "BucketEncryption": {"ServerSideEncryptionConfiguration": [
                    {"ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]},
                "LifecycleConfiguration": {"Rules": [
                    {"Id": "ExpireVoice", "Status": "Enabled", "ExpirationInDays": 1}]}}},
            "WorkflowRole": {"Type": "AWS::IAM::Role", "Properties": {
                "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [{
                    "Effect": "Allow", "Principal": {"Service": "states.amazonaws.com"},
                    "Action": "sts:AssumeRole"}]},
                "Policies": [{"PolicyName": "InvokeCommands", "PolicyDocument": {
                    "Version": "2012-10-17", "Statement": [{
                        "Effect": "Allow", "Action": "lambda:InvokeFunction",
                        "Resource": {"Fn::GetAtt": ["Commands", "Arn"]}}]}}]}},
            "DeliveryFlow": {"Type": "AWS::StepFunctions::StateMachine", "Properties": {
                "StateMachineType": "STANDARD", "Definition": workflow(),
                "RoleArn": {"Fn::GetAtt": ["WorkflowRole", "Arn"]}}},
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
                    "VoiceBucket": {"Value": {"Ref": "VoiceMedia"}},
                    "VoiceQueueUrl": {"Value": {"Ref": "VoiceChecks"}},
                    "DeliveryFlowArn": {"Value": {"Ref": "DeliveryFlow"}},
                    "CommandFunction": {"Value": {"Ref": "Commands"}}},
    }


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
