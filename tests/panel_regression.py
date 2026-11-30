import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


repo_root = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(repo_root / "plugin" / "scripts"))


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout.strip()


def main():
    with TemporaryDirectory(prefix="capacity-panel-regression-", dir=repo_root) as tmp:
        root = Path(tmp).resolve()
        os.environ.update(USERPROFILE=str(root), HOME=str(root), GIT_CONFIG_GLOBAL=str(root / "fake-gitconfig"), GIT_CONFIG_NOSYSTEM="1")
        import md_hooks
        import md_steward
        import panel_api

        def call(action, **payload):
            return panel_api.dispatch(action, payload)

        repo = root / "project"
        repo.mkdir()
        assert call("presets")[1]["manualRoot"] == ""
        assert call("remember-workspace", path=str(repo))[0] == 200
        assert call("presets")[1]["manualRoot"] == str(repo)
        assert call("remember-workspace", path=str(root / "missing"))[0] == 400
        assert call("presets")[1]["manualRoot"] == str(repo)
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Capacity Test")
        git(repo, "config", "user.email", "example@example.invalid")
        marker = "CAPACITY_UNIQUE_END_MARKER"
        original = b"\xef\xbb\xbf# Long note\r\n" + b"abc\r\n" * 24100 + marker.encode() + b"\r\n"
        file = repo / "SPEC.md"
        file.write_bytes(original)
        git(repo, "add", "SPEC.md")
        git(repo, "commit", "-m", "Test baseline")
        head = git(repo, "rev-parse", "HEAD")

        status, data = call("read", filePath=str(file))
        assert status == 200 and marker in data["content"] and not data["truncated"]
        status, listing = call("files", root=str(repo), query=marker)
        assert status == 200 and listing["items"][0]["name"] == "SPEC.md"
        payload = dict(filePath=str(file), revision=data["revision"], content=data["content"].replace("# Long note", "# Edited note", 1))
        status, preview = call("save", **payload, apply=False)
        assert status == 200 and preview["addedCount"] == preview["removedCount"] == 1
        project_index = repo / ".git" / "index"
        index = project_index.read_bytes()
        (repo / ".git" / "index.lock").touch()
        status, saved = call("save", **payload, apply=True)
        assert status == 200 and saved["applied"] and saved["vaultHash"], saved
        assert file.read_bytes() == original.replace(b"# Long note", b"# Edited note", 1)
        assert git(repo, "rev-parse", "HEAD") == head and project_index.read_bytes() == index

        status, history = call("history", filePath=str(file))
        assert status == 200
        older = next(row["hash"] for row in history["commits"] if row["subject"].startswith("pre-panel-edit:"))
        status, diff = call("diff", filePath=str(file), commit=older)
        assert status == 200 and diff["removedCount"] == diff["addedCount"] == 1 and diff["revision"] == saved["revision"]
        file.write_bytes(b"Updated in another editor\n")
        status, _ = call("rollback", filePath=str(file), commit=older, revision=diff["revision"], apply=True)
        assert status == 409 and file.read_bytes() == b"Updated in another editor\n"
        status, _ = call("save", filePath=str(file), revision=saved["revision"], content="stale draft", apply=True)
        assert status == 409 and file.read_bytes() == b"Updated in another editor\n"
        status, diff = call("diff", filePath=str(file), commit=older)
        status, rolled = call("rollback", filePath=str(file), commit=older, revision=diff["revision"], apply=True)
        assert status == 200 and rolled["applied"] and file.read_bytes() == original
        assert git(repo, "rev-parse", "HEAD") == head and project_index.read_bytes() == index
        assert call("read", filePath=str(file))[1]["revision"] == rolled["revision"]

        status, draft = call("read", filePath=str(file))
        assert status == 200
        vault = md_steward.MD_HISTORY_VAULT
        assert vault.is_relative_to(root)
        vault_lock = vault / ".git" / "index.lock"
        vault_lock.touch()
        status, error = call("save", filePath=str(file), revision=draft["revision"], content="New draft", apply=True)
        assert status == 503 and file.read_bytes() == original, error
        decision = md_hooks.handle_pre_tool({"toolCall": {"args": {"TargetFile": str(file)}}})
        assert decision["decision"] == "force_ask" and "备份失败" in decision["reason"], decision
        assert "新文件" in md_hooks.handle_pre_tool({"toolCall": {"args": {"TargetFile": str(repo / "new.md")}}})["reason"]
        vault_lock.unlink()

        real_snapshot = md_steward.snapshot_md
        def fail_after_write(target, reason, **kwargs):
            if reason.startswith("post-panel-edit:"):
                raise OSError("Simulated post-write backup problem")
            return real_snapshot(target, reason, **kwargs)

        md_steward.snapshot_md = fail_after_write
        status, result = call("save", filePath=str(file), revision=draft["revision"], content="New draft", apply=True)
        assert status == 200 and result["applied"] and "备份失败" in result["warning"] and file.read_bytes().endswith(b"New draft")
        md_steward.snapshot_md = real_snapshot
        assert real_snapshot(file, "Recovered post-write snapshot")

        bad = repo / "invalid.md"
        bad.write_bytes(b"\xffnot utf-8")
        assert call("read", filePath=str(bad))[0] == 422
        assert bad.read_bytes() == b"\xffnot utf-8"
        assert not list(repo.glob(".capacity-*"))
        print("PASS: persisted directory, full read/search, BOM/CRLF round-trip, stale saves and rollbacks, byte-exact rollback, no project Git changes, pre/post backup errors and non-UTF-8 protection")


if __name__ == "__main__":
    main()
