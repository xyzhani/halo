#!/usr/bin/env python3
"""Launch a Halo Coach training run as a Hugging Face Job on one H200.

The repo snapshot (Halo code + halo-coach data) is packed, uploaded to the PRIVATE bucket
xyzhani1/halo-coach-runs under inputs/<code_tag>/code.tgz, and the bucket is mounted read-write at
/mnt/runs in the job. The job writes the adapter, logs and eval outputs to /mnt/runs/<run_name>/.
The job gets no HF token (no secrets): the mount is platform-managed and the base model is public.

  launch_hf_job.py --run-name smoke-001 --max-steps 5 --eval-n 16 --timeout 900
  launch_hf_job.py --run-name run1 --timeout 14400
  launch_hf_job.py --status <job_id>
  launch_hf_job.py --pull run1 --dest ./runs/run1
Needs huggingface_hub>=2.6 and an authenticated HfApi (here: custom.huggingface surrogate via hfapi.py).
"""
import argparse, io, os, subprocess, sys, tarfile, time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BUCKET = "xyzhani1/halo-coach-runs"
IMAGE = "public.ecr.aws/whitecircle/halo:hopper-1.3.0"
FLAVOR = "h200"
CODE_PATHS = ["halo", "scripts", "jinja-templates", "launcher-configs", "pyproject.toml",
              "halo-coach/train", "halo-coach/eval", "halo-coach/teacher/student_system.txt",
              "halo-coach/data/train_v1/train.part1.jsonl", "halo-coach/data/train_v1/train.part2.jsonl",
              "halo-coach/data/train_v1/val.jsonl", "halo-coach/data/train_v1/leads.jsonl"]
OPTIONAL_PATHS = ["halo-coach/data/hard_test_v1/leads.jsonl", "halo-coach/data/real_test_v1/leads.jsonl", "halo-coach/data/train_v2_extra/train.jsonl"]


def get_api():
    sys.path.insert(0, os.path.expanduser("~/workspace/custom-connectors/custom.huggingface/bin"))
    from hfapi import api
    return api()


def pack():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for p in CODE_PATHS + [q for q in OPTIONAL_PATHS if os.path.exists(os.path.join(REPO, q))]:
            t.add(os.path.join(REPO, p), arcname=p,
                  filter=lambda ti: None if "__pycache__" in ti.name else ti)
    return buf.getvalue()


def code_tag():
    sha = subprocess.run(["git", "-C", REPO, "rev-parse", "--short=10", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", REPO, "status", "--porcelain", "--", "halo-coach", "halo", "scripts"],
                           capture_output=True, text=True).stdout.strip()
    return f"{sha}{'-dirty' + time.strftime('%H%M%S') if dirty else ''}"


def launch(a):
    from huggingface_hub import Volume
    api = get_api()
    tag = code_tag()
    data = pack()
    print(f"code_tag={tag} tgz={len(data)/1e6:.1f}MB")
    api.batch_bucket_files(BUCKET, add=[(data, f"inputs/{tag}/code.tgz")])
    env = {"RUN_NAME": a.run_name, "CODE_TAG": tag}
    if a.max_steps:
        env["MAX_STEPS"] = str(a.max_steps)
    if a.eval_n:
        env["EVAL_N"] = str(a.eval_n)
    if a.skip_base_eval:
        env["SKIP_BASE_EVAL"] = "1"
    if a.skip_train:
        env["SKIP_TRAIN"] = "1"
    if a.repeats:
        env["REPEATS"] = "1"
    if a.general_skills:
        env["GENERAL_SKILLS"] = "1"
        env.update({k: v for k, v in os.environ.items() if k.startswith("GS_")})
    for k, v in (("CONFIG", a.config), ("TRAIN_SET", a.train_set), ("EVAL_SETS", a.eval_sets), ("ADAPTERS", a.adapters)):
        if v:
            env[k] = v
    cmd = ["bash", "-c",
           f"mkdir -p /tmp/e && tar -xzf /mnt/runs/inputs/{tag}/code.tgz -C /tmp/e halo-coach/train/job_entry.sh "
           f"&& bash /tmp/e/halo-coach/train/job_entry.sh"]
    job = api.run_job(image=IMAGE, command=cmd, env=env, flavor=FLAVOR, timeout=a.timeout,
                      volumes=[Volume(type="bucket", source=BUCKET, mount_path="/mnt/runs")],
                      name=f"halo-coach-{a.run_name}", labels={"project": "halo-coach", "run": a.run_name})
    print("job", job.id, job.url, job.status)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-name")
    ap.add_argument("--max-steps", type=int)
    ap.add_argument("--eval-n", type=int)
    ap.add_argument("--skip-base-eval", action="store_true")
    ap.add_argument("--skip-train", action="store_true")
    ap.add_argument("--general-skills", action="store_true", help="run eval/general_skills.sh (base + --adapters) only")
    ap.add_argument("--repeats", action="store_true", help="run eval/reproduce.sh on base + public adapter, hard set, seeds 42 43 44")
    ap.add_argument("--config")
    ap.add_argument("--train-set")
    ap.add_argument("--eval-sets", help='e.g. "val hard"')
    ap.add_argument("--adapters", help='e.g. "run1=/mnt/runs/run1/model"')
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--status")
    ap.add_argument("--pull")
    ap.add_argument("--dest")
    a = ap.parse_args()
    if a.status:
        j = get_api().inspect_job(job_id=a.status)
        print(j.status, j.created_at)
    elif a.pull:
        api = get_api()
        files = [f for f in api.list_bucket_tree(BUCKET, prefix=a.pull, recursive=True) if getattr(f, "type", "file") == "file"]
        dest = a.dest or os.path.join(".", a.pull)
        api.download_bucket_files(BUCKET, [(f, os.path.join(dest, os.path.relpath(f.path, a.pull))) for f in files])
        print("pulled", len(files), "files to", dest)
    else:
        launch(a)


if __name__ == "__main__":
    main()
