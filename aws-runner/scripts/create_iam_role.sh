#!/usr/bin/env bash
set -euo pipefail
source ./config.env || true


: "${AWS_REGION:?Need AWS_REGION}"
: "${S3_BUCKET:?Need S3_BUCKET}"
: "${EC2_INSTANCE_PROFILE_NAME:?Need EC2_INSTANCE_PROFILE_NAME}"


ROLE_NAME="aws-runner-role"
POLICY_NAME="aws-runner-s3-policy"


ASSUME_ROLE_DOC='{
"Version": "2012-10-17",
"Statement": [
{
"Effect": "Allow",
"Principal": {"Service": "ec2.amazonaws.com"},
"Action": "sts:AssumeRole"
}
]
}'


POLICY_DOC=$(cat <<JSON
{
"Version": "2012-10-17",
"Statement": [
{
"Effect": "Allow",
"Action": ["s3:GetObject","s3:PutObject","s3:ListBucket"],
"Resource": [
"arn:aws:s3:::$S3_BUCKET",
"arn:aws:s3:::$S3_BUCKET/*"
]
}
]
}
JSON
)


if ! aws iam get-role --role-name "$ROLE_NAME" >/dev/null 2>&1; then
echo "[iam] Creating role $ROLE_NAME"
aws iam create-role --role-name "$ROLE_NAME" --assume-role-policy-document "$ASSUME_ROLE_DOC" >/dev/null
else
echo "[iam] Role exists: $ROLE_NAME"
fi


if ! aws iam get-role-policy --role-name "$ROLE_NAME" --policy-name "$POLICY_NAME" >/dev/null 2>&1; then
echo "[iam] Attaching inline policy $POLICY_NAME"
aws iam put-role-policy --role-name "$ROLE_NAME" --policy-name "$POLICY_NAME" --policy-document "$POLICY_DOC" >/dev/null
else
echo "[iam] Inline policy exists: $POLICY_NAME"
fi


if ! aws iam get-instance-profile --instance-profile-name "$EC2_INSTANCE_PROFILE_NAME" >/dev/null 2>&1; then
echo "[iam] Creating instance profile $EC2_INSTANCE_PROFILE_NAME"
aws iam create-instance-profile --instance-profile-name "$EC2_INSTANCE_PROFILE_NAME" >/dev/null
aws iam add-role-to-instance-profile --instance-profile-name "$EC2_INSTANCE_PROFILE_NAME" --role-name "$ROLE_NAME" >/dev/null
else
echo "[iam] Instance profile exists: $EC2_INSTANCE_PROFILE_NAME"
fi