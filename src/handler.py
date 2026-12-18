import os
import boto3
from .store import Store
from .delivery import delivery

commands = Store(boto3.client("dynamodb"), os.environ["TABLE"])


def handler(event, context):
    try:
        if event.get("operation") == "delivery":
            result = delivery(commands, **{k: v for k, v in event.items() if k != "operation"})
        else:
            result = commands.apply(**event)
    except (TypeError, ValueError) as error:
        return {"accepted": False, "error": str(error)}
    return {"accepted": True, "result": result}
