#!/usr/bin/env python3
"""Delete this app's CloudFormation stack, including its frontend bucket.

`sam delete` cannot remove the frontend S3 bucket while it still holds the built
frontend files, so this script:

1. finds the bucket in the stack's FrontendBucketName output,
2. empties it, and
3. runs `sam delete` to delete the stack (and SAM's uploaded deployment files).

The stack name and region come from samconfig.toml in this folder, and can be overridden.
Deleting the stack is permanent: it also deletes the app's DynamoDB tables and all their data.

Needs: the AWS CLI and the SAM CLI, with credentials for the account the app is deployed in.

Usage: ./delete-stack.py [--stack-name NAME] [--region REGION] [--profile PROFILE] [--yes]
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:
    tomllib = None

OUTPUT_KEY = 'FrontendBucketName'
BUCKET_RE = re.compile(r'^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$')


def fail(message):
    print(f'Error: {message}', file=sys.stderr)
    sys.exit(1)


def read_samconfig(folder):
    """stack_name and region from samconfig.toml (the [default.global.parameters] section)."""
    path = folder / 'samconfig.toml'
    if not path.exists():
        return {}
    text = path.read_text(encoding='utf-8')
    if tomllib:
        try:
            params = tomllib.loads(text).get('default', {}).get('global', {}).get('parameters', {})
            return {k: params[k] for k in ('stack_name', 'region') if k in params}
        except ValueError:
            return {}
    found = {}  # old Python without tomllib: the first matching line is in the global section
    for key in ('stack_name', 'region'):
        match = re.search(rf'^{key}\s*=\s*"([^"]+)"', text, flags=re.M)
        if match:
            found[key] = match.group(1)
    return found


class Aws:
    def __init__(self, region, profile):
        self.base = ['--region', region] + (['--profile', profile] if profile else [])

    def run(self, args, check=True):
        result = subprocess.run(['aws', *args, *self.base], capture_output=True, text=True)
        if check and result.returncode != 0:
            fail(f'`aws {" ".join(args)}` failed:\n{(result.stderr or result.stdout).strip()}')
        return result


def main():
    script_dir = Path(__file__).resolve().parent
    config = read_samconfig(script_dir)
    parser = argparse.ArgumentParser(description='Empty the frontend bucket, then delete the stack.')
    parser.add_argument('--stack-name', default=config.get('stack_name'))
    parser.add_argument('--region', default=config.get('region'))
    parser.add_argument('--profile', default=None, help='AWS profile to use')
    parser.add_argument('--yes', '-y', action='store_true', help="don't ask for confirmation")
    args = parser.parse_args()

    if not args.stack_name or not args.region:
        fail('Could not find the stack name or region in samconfig.toml. Pass --stack-name and --region.')
    for tool in ('aws', 'sam'):
        if not shutil.which(tool):
            fail(f'`{tool}` is not installed or not on PATH.')
    aws = Aws(args.region, args.profile)

    account = aws.run(['sts', 'get-caller-identity', '--query', 'Account', '--output', 'text']).stdout.strip()

    # 1. Find the frontend bucket in the stack outputs.
    query = ("Stacks[0].[StackStatus, "
             f"Outputs[?OutputKey=='{OUTPUT_KEY}'].OutputValue | [0]]")
    result = aws.run(['cloudformation', 'describe-stacks', '--stack-name', args.stack_name,
                      '--query', query, '--output', 'text'], check=False)
    if result.returncode != 0:
        if 'does not exist' in result.stderr:
            fail(f'The stack "{args.stack_name}" was not found in {args.region} (account {account}).')
        fail(f'Could not read stack "{args.stack_name}":\n{result.stderr.strip()}')
    status, _, bucket = result.stdout.strip().partition('\t')
    bucket = '' if bucket in ('None', 'null') else bucket
    if bucket and not BUCKET_RE.match(bucket):
        fail(f'The {OUTPUT_KEY} output "{bucket}" is not a valid bucket name; refusing to continue.')

    print(f'Account:  {account}')
    print(f'Region:   {args.region}')
    print(f'Stack:    {args.stack_name}  ({status})')
    print(f'Bucket:   {bucket or "(none found in the stack outputs)"}')
    print()
    print('This permanently deletes the stack and everything in it: the frontend files, the API,')
    print('the DynamoDB tables and ALL the data in them. A dev box for this app, if you launched one,')
    print('is not part of this stack; terminate it from the Dev Box page first.')
    if not args.yes:
        answer = input(f'\nType the stack name ({args.stack_name}) to continue: ').strip()
        if answer != args.stack_name:
            fail('Cancelled.')

    # 2. Empty the bucket.
    if bucket:
        print(f'\nEmptying s3://{bucket} ...')
        result = aws.run(['s3', 'rm', f's3://{bucket}', '--recursive', '--only-show-errors'], check=False)
        if result.returncode != 0:
            if 'NoSuchBucket' in result.stderr:
                print('The bucket no longer exists; nothing to empty.')
            else:
                fail(f'Could not empty the bucket:\n{result.stderr.strip()}')
        else:
            left = aws.run(['s3api', 'list-objects-v2', '--bucket', bucket, '--max-items', '1',
                            '--query', 'length(Contents || `[]`)', '--output', 'text'], check=False)
            if left.returncode == 0 and left.stdout.strip() not in ('0', ''):
                fail(f'The bucket still has files after emptying it (is versioning on?): s3://{bucket}')
            print('Bucket is empty.')
    else:
        print('\nNo frontend bucket found in the stack outputs; skipping the emptying step.')

    # 3. Delete the stack.
    print(f'\nRunning: sam delete --stack-name {args.stack_name} --region {args.region}')
    sam = ['sam', 'delete', '--stack-name', args.stack_name, '--region', args.region, '--no-prompts']
    if args.profile:
        sam += ['--profile', args.profile]
    code = subprocess.run(sam, cwd=script_dir).returncode
    if code != 0:
        fail('`sam delete` failed. The bucket is already empty, so you can run this script again.')
    print(f'\nDeleted {args.stack_name}.')


if __name__ == '__main__':
    main()
