# Deploy lên AWS EC2

API chạy trên **một** EC2 instance, dạng container dài hạn:

```
Internet ──443──> Caddy (TLS, reverse proxy, WebSocket) ──> api (uvicorn, 1 worker)
                                                         └─> redis
api ──> Postgres (RDS hoặc DB hiện có), S3/Supabase Storage, SMTP, LLM provider
GitHub Actions ──OIDC──> ECR (image) + SSM Run Command (deploy.sh trên instance)
```

File chạy trên máy nằm trong [`deploy/ec2/`](deploy/ec2/): `docker-compose.yml`,
`Caddyfile`, `deploy.sh`, `migrate.sh`. CI ở
[`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Vì sao EC2 (một container dài hạn), không phải Lambda

- Chat (`/ws`) giữ kết nối Socket.IO lâu dài, mà Lambda chỉ sống trong thời
  gian xử lý một request.
- Các cron (đóng job hết hạn, job-alert digest, nhắc lịch phỏng vấn, phân tích
  CV, dọn token và CV) chạy bằng APScheduler **bên trong process**.
- Danh sách ai đang online và các room chat nằm trong bộ nhớ của process.

Vì vậy chỉ được chạy **đúng một container `api`**. Hai replica sẽ chạy cron hai
lần và tách người dùng chat ra hai process. Muốn scale ngang thì trước hết phải
tách cron ra và cho Socket.IO dùng Redis adapter.

Process detection (`Dockerfile.detection`) **không cần deploy**: từ khi bỏ
monitoring, API không còn gọi tới nó.

## 1. Chuẩn bị AWS (một lần)

1. **ECR**: tạo repository, ví dụ `recruitment-platform-api` (bật scan on push
   nếu muốn). Nên thêm lifecycle policy giữ khoảng 20 image gần nhất.
2. **IAM role cho EC2** (instance profile), gắn hai managed policy:
   - `AmazonSSMManagedInstanceCore` (để CI chạy lệnh qua SSM, không cần SSH);
   - `AmazonEC2ContainerRegistryReadOnly` (để `deploy.sh` pull image).
3. **EC2**: Amazon Linux 2023, `t3.small` (2 GB RAM) là đủ vì image không có
   torch; ổ gp3 20 GB. Gắn instance profile ở bước 2 và một **Elastic IP**.
   Security group chỉ mở **80 và 443** từ Internet (80 để Let's Encrypt cấp
   chứng chỉ và chuyển sang HTTPS). Không cần mở 22: vào máy bằng SSM Session
   Manager.
4. **Postgres**: RDS PostgreSQL 16, hoặc giữ DB đang dùng. Nếu là RDS, security
   group của RDS cho phép cổng 5432 **chỉ từ security group của EC2**, không
   public.
5. **DNS**: tạo bản ghi A, ví dụ `api.example.com`, trỏ tới Elastic IP. Phải có
   trước lần chạy đầu tiên, nếu không Caddy không xin được chứng chỉ.

## 2. Cài đặt máy (một lần)

Vào máy bằng Session Manager (`aws ssm start-session --target <instance-id>`):

```bash
sudo dnf install -y docker git
sudo systemctl enable --now docker
# Docker Compose v2 plugin
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -fsSL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
docker compose version

# Thư mục ứng dụng: chép 4 file trong deploy/ec2/ của repo này vào đây
sudo mkdir -p /opt/recruitment-api
cd /opt/recruitment-api
sudo git clone --depth 1 https://github.com/vanthan04/recruitment-platform-api.git /tmp/api
sudo cp /tmp/api/deploy/ec2/* /opt/recruitment-api/
sudo chmod +x deploy.sh migrate.sh
sudo rm -rf /tmp/api
```

Khi các file trong `deploy/ec2/` thay đổi, chép lại theo cách trên. CI chỉ thay
image, không đồng bộ các file này.

Tạo `/opt/recruitment-api/.env` (quyền chỉ root đọc được):

```bash
sudo touch .env && sudo chmod 600 .env && sudo nano .env
```

Docker đọc file này theo dạng `KEY=value` từng dòng, **không** đặt giá trị
trong dấu nháy.

## 3. Biến môi trường (`/opt/recruitment-api/.env`)

Cùng tên biến với bản NestJS. Thêm hai biến riêng cho EC2: `API_DOMAIN` (Caddy
đọc) và `REDIS_URL` trỏ vào container Redis.

**Bắt buộc**

| Biến | Giá trị |
|------|---------|
| `NODE_ENV` | `production` (bật cookie `Secure` + `SameSite=None`, bắt buộc có `CORS_ORIGIN`) |
| `API_DOMAIN` | domain của API, ví dụ `api.example.com` |
| `DATABASE_URL` | `postgresql://user:pass@host:5432/db?schema=public`: chuỗi kiểu Prisma, API tự đổi sang asyncpg. Thêm `sslmode=require` nếu dùng RDS bắt SSL |
| `REDIS_URL` | `redis://redis:6379` (container trong compose). Để trống thì vẫn chạy nhưng **tắt khoá đăng nhập** sau nhiều lần sai |
| `CORS_ORIGIN` | origin chính xác của FE, ví dụ `https://app.example.com` |
| `FRONTEND_URL` | URL FE (dùng trong email và redirect OAuth) |
| `JWT_SECRET`, `JWT_EXPIRATION`, `JWT_REFRESH_SECRET`, `JWT_REFRESH_EXPIRATION` | như bản NestJS |
| `MAIL_HOST`, `MAIL_PORT`, `MAIL_USER`, `MAIL_PASS`, `MAIL_FROM` | SMTP |
| Storage | `STORAGE_PROVIDER=s3` với `S3_REGION`, `S3_BUCKET` (tuỳ chọn `S3_ENDPOINT`, `S3_FORCE_PATH_STYLE`; `S3_ACCESS_KEY` + `S3_SECRET_KEY` đi theo cặp, bỏ trống cả hai thì dùng IAM role của instance — role cần quyền `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject` trên bucket), **hoặc** `STORAGE_PROVIDER=supabase` với `SUPABASE_PROJECT_REF`, `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY`, `SUPABASE_S3_SECRET_KEY`, `SUPABASE_STORAGE_BUCKET` (tuỳ chọn `SUPABASE_PUBLIC_URL_BASE`) |

**Tuỳ chọn**

- OAuth: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_CALLBACK_URL`,
  `FACEBOOK_CLIENT_ID`, `FACEBOOK_CLIENT_SECRET`, `FACEBOOK_CALLBACK_URL`.
  Callback URL đổi sang domain mới, ví dụ
  `https://api.example.com/api/v1/auth/google/callback`, và cập nhật ở Google /
  Facebook console.
- AI: `*_AI_PROVIDER` / `*_AI_MODEL` cho `MATCHING`, `CV_ANALYSIS`, `SCREENING`,
  `SKILL_SUGGESTION`, `JOB_DRAFT`; `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`,
  `GOOGLE_API_KEY`; `AI_*` (xem README). Thiếu key thì app vẫn chạy, các route
  AI trả 503.
- Giới hạn upload: `CV_MAX_FILE_SIZE` (10 MB), `GENERIC_UPLOAD_MAX_FILE_SIZE`
  (5 MB). Nếu nâng quá 20 MB thì nâng cả `request_body max_size` trong
  `Caddyfile`.
- `LOG_LEVEL`.
- **Không set** `GLOBAL_THROTTLE_LIMIT` / `AUTH_THROTTLE_LIMIT` ở production:
  giá trị mặc định (60 và 5) là giới hạn bảo mật thật.

Docker Compose (với `API_DOMAIN`) và container `api` (với mọi biến còn lại)
cùng đọc file này. `docker-compose.yml` tự đặt `FORWARDED_ALLOW_IPS=*` cho
`api`: chỉ Caddy gọi được tới API, và nhờ vậy uvicorn lấy đúng IP người dùng
từ `X-Forwarded-For`. Thiếu biến này thì mọi request trông như đến từ Caddy và
toàn bộ người dùng dùng chung một bộ đếm rate limit.

## 4. Migration DB và seed RBAC

Schema vẫn do **Prisma migrations của `recruitment-platform-be`** quản lý.
Image API không có Prisma và **không tự migrate lúc khởi động** (khác với
container Railway của bản NestJS). Chạy trên máy EC2 (nơi kết nối được DB):

```bash
sudo git clone --depth 1 https://github.com/vanthan04/recruitment-platform-be.git /opt/recruitment-platform-be
sudo /opt/recruitment-api/migrate.sh /opt/recruitment-platform-be
```

Nếu repo BE private thì clone bằng token hoặc deploy key. Script chạy
`prisma migrate deploy` rồi `npm run db:seed` (RBAC roles/permissions; auth phụ
thuộc vào đó) trong một container Node tạm, dùng cùng `.env`. Cả hai bước đều
idempotent.

**Thứ tự khi có migration mới:** `git -C /opt/recruitment-platform-be pull`,
chạy `migrate.sh`, **rồi mới** deploy code cần cột mới. Không bao giờ chạy
`db:seed:demo` trên production.

## 5. GitHub Actions (một lần)

**OIDC provider**: IAM → Identity providers → thêm
`token.actions.githubusercontent.com`, audience `sts.amazonaws.com`.

**IAM role cho GitHub** (ví dụ `github-recruitment-api-deploy`), trust policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": { "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com" },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": { "token.actions.githubusercontent.com:aud": "sts.amazonaws.com" },
      "StringLike": {
        "token.actions.githubusercontent.com:sub": [
          "repo:vanthan04/recruitment-platform-api:ref:refs/heads/main",
          "repo:vanthan04/recruitment-platform-api:environment:production"
        ]
      }
    }
  }]
}
```

Job `build` chạy trên `main` (sub `ref:refs/heads/main`); job `deploy` chạy
trong environment `production` (sub `environment:production`). Vì vậy cần cả
hai dòng.

Permission policy của role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": "ecr:GetAuthorizationToken", "Resource": "*" },
    {
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:CompleteLayerUpload",
        "ecr:InitiateLayerUpload", "ecr:PutImage", "ecr:UploadLayerPart"
      ],
      "Resource": "arn:aws:ecr:<REGION>:<ACCOUNT_ID>:repository/recruitment-platform-api"
    },
    {
      "Effect": "Allow",
      "Action": "ssm:SendCommand",
      "Resource": [
        "arn:aws:ssm:<REGION>::document/AWS-RunShellScript",
        "arn:aws:ec2:<REGION>:<ACCOUNT_ID>:instance/<INSTANCE_ID>"
      ]
    },
    { "Effect": "Allow", "Action": "ssm:GetCommandInvocation", "Resource": "*" }
  ]
}
```

**Repository variables** (Settings → Secrets and variables → Actions →
Variables; không phải secret vì không có giá trị bí mật):

| Variable | Ví dụ |
|----------|-------|
| `AWS_REGION` | `ap-southeast-1` |
| `AWS_ROLE_ARN` | `arn:aws:iam::<ACCOUNT_ID>:role/github-recruitment-api-deploy` |
| `ECR_REPOSITORY` | `recruitment-platform-api` |
| `EC2_INSTANCE_ID` | `i-0123456789abcdef0` |

Chưa set `AWS_ROLE_ARN` thì `build`/`deploy` được bỏ qua và CI chỉ chạy test.
Tuỳ chọn: ở Settings → Environments → `production`, bật "Required reviewers"
để mỗi lần deploy phải có người duyệt.

## 6. Luồng deploy

Mỗi push lên `main`:

1. `test`: `ruff format --check`, `ruff check`, `pytest` (gồm test detection).
2. `build`: build `Dockerfile.api`, push `<registry>/<repo>:<commit-sha>` lên ECR.
3. `deploy`: SSM chạy `deploy.sh <image>` trên instance. Script pull image, chỉ
   khởi động lại container `api`, đợi healthcheck `/api/v1/healthcheck`, ghi
   image cũ vào `.last-image`. Không healthy trong 120 giây thì job đỏ và in
   log container.

Pull request chỉ chạy `test`.

**Lần đầu** (trước khi có CI, hoặc để thử tay): build và push image, rồi trên
máy chạy `sudo /opt/recruitment-api/deploy.sh <registry>/<repo>:<tag>`.

**Rollback:**

```bash
sudo /opt/recruitment-api/deploy.sh "$(cat /opt/recruitment-api/.last-image)"
```

Hoặc chạy lại job `deploy` của một commit cũ trên GitHub Actions.

**Xem log và trạng thái:**

```bash
cd /opt/recruitment-api
sudo docker compose ps
sudo docker compose logs -f --tail 200 api
```

Mỗi lần deploy, container `api` khởi động lại nên các kết nối chat bị ngắt vài
giây; client Socket.IO tự kết nối lại.

## 7. Phía frontend (Vercel)

- `BACKEND_URL` (BFF gọi server-side) và `NEXT_PUBLIC_BACKEND_URL` (socket chat
  từ trình duyệt) đổi sang `https://<API_DOMAIN>`.
- `CORS_ORIGIN` của API phải khớp đúng origin FE.

## 8. Chuyển từ Railway (bản NestJS) sang EC2

1. Dựng EC2 theo mục 1–3, dùng **cùng DB** với bản NestJS đang chạy (schema
   giống hệt nhau).
2. Deploy, rồi kiểm tra `https://<API_DOMAIN>/api/v1/healthcheck` và
   `/api/v1/docs`.
3. Đổi biến backend của FE sang domain mới, redeploy FE.
4. Theo dõi log một thời gian rồi tắt service Railway. Không để cả hai chạy
   lâu: cả hai cùng chạy cron trên một DB.
5. Từ đây chạy migration bằng `migrate.sh` (mục 4). Container Railway của bản
   NestJS không còn tự migrate nữa.

## Giới hạn hiện tại

- Một instance là một điểm lỗi: máy chết thì API ngừng cho tới khi khôi phục.
  Có thể bật EC2 auto-recovery (CloudWatch alarm) và backup RDS tự động.
- Bản NestJS bắt buộc `S3_ACCESS_KEY`/`S3_SECRET_KEY`; bản Python cho bỏ trống
  cả hai để dùng IAM role của instance. Nếu chạy lại bản NestJS với cùng `.env`
  thì phải điền lại hai biến này.
