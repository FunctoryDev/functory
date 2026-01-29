# aws_runner


Small orchestrator to run short jobs on EC2 with prebuilt language layers + dynamic deps.


## Philosophy
- You **own language installations** (Python/Node/Go) via Dockerfiles under `layers/`
- The runner **auto-installs deps** for each job (pip/npm/go) and then **republishes a layer** for fast reuse
- Minimal IAM: EC2 role limited to your bucket


## Quickstart


1. Copy `config.env.example` to `config.env` and set values
2. `make buckets`
3. `make role`
4. `make layers && make upload`
5. `make package` (uploads `runner.zip`)
6. Prepare a job spec (see `examples/`) and upload its assets to S3
7. `make launch JOB_SPEC=examples/job_spec.python.json`
8. When done: `make terminate` (or pass `INSTANCE_ID=...`)


## Job spec
See comments in `runner/runner.py`. Typical keys:
- `language`: `python|node|go`
- `entry`: the entrypoint within the unpacked code
- *Language-specific deps fields* (e.g. `requirements_s3_key`, `package_json_s3_key`...)
- `code_s3_key`: zip of job code
- `workdir`: workspace path
- `outputs_s3_prefix`: S3 prefix where the runner uploads an `output.zip`


## Layers republishing strategy
- Python: after `pip install -r requirements.txt`, the runner tars the venv `site-packages` and uploads to `layers/python/<ver>/by-req/<sha>.tar.gz`, updates `latest.txt` and `latest.tar.gz`.
- Node: after `npm ci`, the runner tars `node_modules` and uploads to `layers/node/<ver>/latest.tar.gz`.
- Go: after `go mod download`, the runner tars the `$GOMODCACHE` and uploads to `layers/go/<ver>/latest.tar.gz`.


## Notes
- This repo does **not** enforce Docker-in-Docker on EC2; it runs jobs directly (faster cold starts).
- If you want immutable runners, bake a custom AMI with your language toolchains preinstalled.
- Logs are printed to console; wire to CloudWatch via EC2 user data or `systemd` as needed.