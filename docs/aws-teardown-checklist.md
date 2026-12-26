# AWS teardown checklist

Console steps for removing the old DevDocAI backend from AWS. The backend now runs on Render at `https://api2-devdocai.nevinbali.me`.

Known from the old deploy workflow: region `ap-south-1` (Mumbai), ECS cluster `devdocai-cluster`, service `devdocai-backend-service`, ECR repository `devdocai-backend`, IAM role `DevDocAI-ECR-Push`. Names of the other resources are not in the repo, so confirm each one in the console before deleting.

**Never write secret values in this file or anywhere else in the repo.**

## Before you start

- [ ] The CI removal is on `main`. Otherwise the next push to `main` tries to deploy to ECS again.
- [ ] `https://api2-devdocai.nevinbali.me/health` returns `status: ok`.
- [ ] On the live site, login, GitHub connect, one pipeline run and chat all work.
- [ ] GitHub webhooks of connected repos (repo → Settings → Webhooks) use `https://api2-devdocai.nevinbali.me/webhooks/github`, not the old `api-devdocai` domain.
- [ ] The console region is **ap-south-1**.
- [ ] The console is on the right AWS account. The account ID in the top right must match the one in the ECS service ARN. If you ever used a second AWS account for DevDocAI, check ECR and billing there too.
- [ ] If the account hosts other projects (in any region), check that a resource is not shared before deleting it. IAM is global, so take extra care in step 11.

## 1. Save the task definition env values

- [ ] ECS → Task definitions → the backend family → latest revision → **JSON** tab.
- [ ] Save the `environment` values in a password manager. For entries under `secrets`, copy the value from Secrets Manager or Parameter Store.
- [ ] Compare the variable names with Render → Environment. `ENCRYPTION_KEY` must be identical, or stored GitHub tokens cannot be decrypted.
- [ ] Note the security groups, subnets, log group and IAM roles it uses. You need these names later.

## 2. Set ECS desired count to 0

- [ ] ECS → Clusters → `devdocai-cluster` → `devdocai-backend-service` → **Update service**.
- [ ] If service auto scaling is on, remove it first, or it can raise the count again.
- [ ] Set **Desired tasks** to `0` → Update, and wait until running tasks is `0`.
- [ ] Test the live site again. This is the last step that is easy to undo, so consider waiting a day here.

## 3. Delete the ECS service and cluster

- [ ] Delete `devdocai-backend-service`.
- [ ] Delete `devdocai-cluster` once it has no services or tasks.
- [ ] Task definitions → deregister all revisions, then delete them. They can hold env values in plain text.

## 4. Delete the ALB and target group

- [ ] EC2 → Load Balancers → select the backend ALB → note its security group → Delete.
- [ ] EC2 → Target Groups → delete the backend target group.

## 5. Delete the ECR repository

- [ ] ECR → Private repositories → `devdocai-backend` → Delete (this removes all images).
- [ ] Delete any old frontend repository too.

## 6. Delete CloudWatch logs

- [ ] CloudWatch → Log groups → delete the backend group (often `/ecs/...`) and any `/aws/ecs/containerinsights/...` group.
- [ ] Delete related alarms and dashboards.

## 7. Delete the NAT gateway and release the Elastic IP

Both cost money even with no traffic.

- [ ] VPC → NAT gateways → Delete, and wait for state **Deleted**.
- [ ] VPC → Elastic IPs → **Release** the address. Deleting the NAT gateway does not release it.
- [ ] VPC → Route tables → remove `0.0.0.0/0` routes shown as **Blackhole**.
- [ ] VPC → Endpoints → delete interface endpoints made for ECS, ECR or logs.

## 8. Delete Secrets Manager secrets

- [ ] Confirm every value is saved (step 1).
- [ ] Secrets Manager → each DevDocAI secret → Actions → **Delete secret**. The waiting period is 7 to 30 days, and you can restore it during that time.
- [ ] Systems Manager → Parameter Store → delete DevDocAI parameters, if any.

## 9. Delete the ACM certificate

- [ ] Certificate Manager → the `api-devdocai` certificate → check **In use by** is empty → Delete.
- [ ] If it is still in use, the ALB from step 4 is not fully gone yet.
- [ ] Also look in `us-east-1` if you ever used CloudFront.

## 10. Delete security groups

- [ ] EC2 → Network Interfaces → no leftover ECS or ALB interfaces remain.
- [ ] Delete the ECS task security group, then the ALB one. If they reference each other, remove those rules first.
- [ ] Leave the `default` group; it cannot be deleted.
- [ ] If you made a VPC only for this project, delete it now. Leave the default VPC.

## 11. Delete IAM roles

- [ ] IAM → Roles → delete `DevDocAI-ECR-Push` (used by GitHub Actions).
- [ ] Delete the DevDocAI task role. Delete `ecsTaskExecutionRole` only if no other ECS app uses it.
- [ ] Delete customer managed policies made for these roles.
- [ ] Identity providers → delete `token.actions.githubusercontent.com` only if no other repo uses it.
- [ ] Users → Security credentials → deactivate, then delete, any access key made for this project. Then remove `AWS_*` and `S3_BUCKET_NAME` from your local `backend/.env`.

## 12. Delete the old Cloudflare record

- [ ] Cloudflare → `nevinbali.me` → DNS → Records → delete `api-devdocai`.
- [ ] Delete the ACM validation CNAME (name starts with `_`, target ends in `acm-validations.aws`).
- [ ] **Keep `api2-devdocai`** (Render) and `devdocai` (Vercel).
- [ ] GitHub OAuth App → no URL uses the old `api-devdocai` domain.

## 13. Verify billing

- [ ] Billing → **Bills** → check charges by service and region.
- [ ] Check again after 24 to 48 hours in Cost Explorer (group by Service, daily). ECS, ELB, VPC and EC2-Other should drop to about 0.
- [ ] Look for leftovers: S3 buckets, RDS, ElastiCache, EBS volumes and snapshots, Route 53 hosted zones.
- [ ] Create a small monthly budget alert.
- [ ] Check the final invoice next month. Charges from before the teardown still appear on it.

When everything is done, this file can be deleted.
