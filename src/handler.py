import os
import boto3
from .store import Store

commands = Store(boto3.client("dynamodb"), os.environ["TABLE"])


def handler(event, context):
    try:
        result = commands.apply(**event)
    except (TypeError, ValueError) as error:
        return {"accepted": False, "error": str(error)}
    return {"accepted": True, "result": result}
