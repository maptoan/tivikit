#!/usr/bin/env python3
"""Bằng chứng trạng thái GitHub CHỈ-ĐỌC (Đợt 1 khép G1, §10.8): xuất JSON đã che gồm
workflow state, environment reviewer/branch policy, TÊN secret environment + repo kèm thời điểm
cập nhật, branch protection main, run đang chạy/chờ. Không đọc/in giá trị secret (API cũng không
trả giá trị), không sửa gì trên GitHub.

  python3 scripts/bang_chung_github.py [--ra bang-chung.json]

Cần gh đã đăng nhập (gh auth status). Repo lấy từ scripts/chinh-sach-phat-hanh.json.
"""
import datetime
import json
import os
import subprocess
import sys

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def gh_api(duong):
    """(dữ liệu, lỗi) từ gh api; lỗi ghi mã/trích ngắn, không ném để bằng chứng vẫn đủ các mục còn lại."""
    r = subprocess.run(["gh", "api", duong], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return None, (r.stderr or r.stdout).strip()[:300]
    try:
        return json.loads(r.stdout), None
    except ValueError:
        return None, "gh api trả không phải JSON"


def ten_secret(danh_sach):
    if not isinstance(danh_sach, dict):
        return None
    return [{"ten": s.get("name"), "cap_nhat": s.get("updated_at")}
            for s in danh_sach.get("secrets", [])]


def lay_bang_chung(repo, environment, gh=gh_api):
    bang = {"repo": repo, "environment": environment,
            "thoi_diem": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    workflows, loi = gh(f"repos/{repo}/actions/workflows")
    bang["workflows"] = ([{"ten": w.get("name"), "file": w.get("path"), "trang_thai": w.get("state")}
                          for w in workflows.get("workflows", [])] if workflows else {"loi": loi})
    env, loi = gh(f"repos/{repo}/environments/{environment}")
    if env:
        reviewers = []
        for rule in env.get("protection_rules", []):
            if rule.get("type") == "required_reviewers":
                reviewers = [r.get("reviewer", {}).get("login") for r in rule.get("reviewers", [])]
        bang["environment_chi_tiet"] = {
            "reviewers": reviewers,
            "prevent_self_review": any(r.get("prevent_self_review") for r in env.get("protection_rules", [])),
            "deployment_branch_policy": env.get("deployment_branch_policy"),
        }
        nhanh, loi_nhanh = gh(f"repos/{repo}/environments/{environment}/deployment-branch-policies")
        bang["environment_chi_tiet"]["branch_policies"] = (
            [b.get("name") for b in nhanh.get("branch_policies", [])] if nhanh else {"loi": loi_nhanh})
    else:
        bang["environment_chi_tiet"] = {"loi": loi}
    secret_env, loi = gh(f"repos/{repo}/environments/{environment}/secrets")
    bang["secret_environment"] = ten_secret(secret_env) if secret_env else {"loi": loi}
    secret_repo, loi = gh(f"repos/{repo}/actions/secrets")
    bang["secret_repository"] = ten_secret(secret_repo) if secret_repo else {"loi": loi}
    protection, loi = gh(f"repos/{repo}/branches/main/protection")
    if protection:
        bang["protection_main"] = {
            "required_status_checks": (protection.get("required_status_checks") or {}).get("contexts"),
            "strict": (protection.get("required_status_checks") or {}).get("strict"),
            "required_pull_request_reviews": bool(protection.get("required_pull_request_reviews")),
            "dismiss_stale_reviews": (protection.get("required_pull_request_reviews") or {}).get("dismiss_stale_reviews"),
            "require_code_owner_reviews": (protection.get("required_pull_request_reviews") or {}).get("require_code_owner_reviews"),
            "allow_force_pushes": (protection.get("allow_force_pushes") or {}).get("enabled"),
            "allow_deletions": (protection.get("allow_deletions") or {}).get("enabled"),
            "enforce_admins": (protection.get("enforce_admins") or {}).get("enabled"),
        }
    else:
        bang["protection_main"] = {"loi": loi}
    dang_chay = {}
    for trang_thai in ("in_progress", "queued"):
        runs, loi = gh(f"repos/{repo}/actions/runs?status={trang_thai}&per_page=20")
        dang_chay[trang_thai] = ([{"id": r.get("id"), "workflow": r.get("name"),
                                   "nhanh": r.get("head_branch"), "tao": r.get("created_at")}
                                  for r in runs.get("workflow_runs", [])] if runs else {"loi": loi})
    bang["run_dang_chay_cho"] = dang_chay
    quyen, loi = gh(f"repos/{repo}/actions/permissions/workflow")
    bang["actions_workflow_permissions"] = quyen if quyen else {"loi": loi}
    return bang


def main(argv):
    with open(os.path.join(GOC, "scripts", "chinh-sach-phat-hanh.json"), encoding="utf-8") as f:
        cs = json.load(f)
    bang = lay_bang_chung(cs["repository"], cs["environment"])
    chu = json.dumps(bang, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if "--ra" in argv:
        duong = argv[argv.index("--ra") + 1]
        with open(duong, "w", encoding="utf-8", newline="\n") as f:
            f.write(chu)
        print(f"Đã ghi bằng chứng (đã che, chỉ tên secret) vào {duong}")
    else:
        print(chu, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
