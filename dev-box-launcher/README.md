# dev-box-launcher
The SAM CLI application of dev-box-launcher, which is a state machine of a couple lambdas. They are used to launch / tear down a dev box for serverless django app.

## AWS region
The region is defined in `samconfig.toml` as `us-west-2`. Change it to different region if needed. Currently, serverless django dev box only support `us-west-2` and `us-east-1`.

## Build and deploy
```
sam build && sam deploy
```
