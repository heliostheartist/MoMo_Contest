#!/usr/bin/env bash
set -euo pipefail

TASK_AWS_REGION="${1:-}"
if [[ -z "$TASK_AWS_REGION" ]]; then
  echo "Usage: bash aws/push-image-to-ecr.sh <allowed-aws-region>" >&2
  exit 2
fi

TASK_AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
TASK_ECR_HOST="$TASK_AWS_ACCOUNT_ID.dkr.ecr.$TASK_AWS_REGION.amazonaws.com"
TASK_ECR_URI="$TASK_ECR_HOST/momo-contest"

if ! aws ecr describe-repositories \
  --repository-names momo-contest \
  --region "$TASK_AWS_REGION" >/dev/null 2>&1; then
  aws ecr create-repository \
    --repository-name momo-contest \
    --region "$TASK_AWS_REGION" >/dev/null
fi

aws ecr get-login-password --region "$TASK_AWS_REGION" \
  | docker login --username AWS --password-stdin "$TASK_ECR_HOST"

docker build --platform linux/amd64 -t momo-contest:latest .
docker tag momo-contest:latest "$TASK_ECR_URI:latest"
docker push "$TASK_ECR_URI:latest"

echo "Image URI: $TASK_ECR_URI:latest"
