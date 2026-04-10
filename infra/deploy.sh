#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$SCRIPT_DIR/deploy.env"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "Error: $ENV_FILE not found."
  echo "Copy deploy.env.example to deploy.env and fill in your values."
  exit 1
fi

# Load variables from deploy.env
set -a
source "$ENV_FILE"
set +a

STACK_NAME="${STACK_NAME:-RAG}"
TEMPLATE="$SCRIPT_DIR/cloudformation_portable.yaml"
ACTION="${1:-create}"   # create | update | delete

case "$ACTION" in
  create|update)
    aws cloudformation "${ACTION}-stack" \
      --stack-name "$STACK_NAME" \
      --template-body "file://$TEMPLATE" \
      --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM \
      --region "$AWS_REGION" \
      --parameters \
        ParameterKey=AWSAccountId,ParameterValue="$AWS_ACCOUNT_ID" \
        ParameterKey=AWSRegion,ParameterValue="$AWS_REGION" \
        ParameterKey=DBMasterPassword,ParameterValue="$DB_MASTER_PASSWORD" \
        ParameterKey=OpenAIApiKey,ParameterValue="$OPENAI_API_KEY" \
        ParameterKey=VpcId,ParameterValue="$VPC_ID" \
        ParameterKey=ALBSecurityGroupId,ParameterValue="$ALB_SECURITY_GROUP_ID" \
        ParameterKey=ECSSecurityGroupId,ParameterValue="$ECS_SECURITY_GROUP_ID" \
        ParameterKey=SubnetId1,ParameterValue="$SUBNET_ID_1" \
        ParameterKey=SubnetId2,ParameterValue="$SUBNET_ID_2" \
        ParameterKey=SubnetId3,ParameterValue="$SUBNET_ID_3" \
        ParameterKey=SubnetId4,ParameterValue="$SUBNET_ID_4" \
        ParameterKey=SubnetId5,ParameterValue="$SUBNET_ID_5" \
        ParameterKey=SubnetId6,ParameterValue="$SUBNET_ID_6"

    echo ""
    echo "Waiting for stack $ACTION to complete..."
    aws cloudformation wait "stack-${ACTION}-complete" \
      --stack-name "$STACK_NAME" \
      --region "$AWS_REGION"
    echo "Done."
    ;;

  delete)
    echo "Deleting stack $STACK_NAME..."
    aws cloudformation delete-stack \
      --stack-name "$STACK_NAME" \
      --region "$AWS_REGION"
    aws cloudformation wait stack-delete-complete \
      --stack-name "$STACK_NAME" \
      --region "$AWS_REGION"
    echo "Stack deleted."
    ;;

  *)
    echo "Usage: $0 [create|update|delete]"
    exit 1
    ;;
esac
