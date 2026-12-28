import json
import subprocess
import sys
import time

import pytest
from conftest import REPO, git
from guard import answer, reply, verdict

DENY = """
git push origin main
git push origin HEAD:main
git push origin work:refs/heads/main
git push -u origin master
git push --force origin main
git push origin +main
git push -f origin work:main
git push origin --delete main
git push origin :main
git push --mirror
git push --all origin
git switch main && git push
git checkout main; git push origin
cd . && git push origin main
git -c user.name=x push origin main
sudo git push origin main
FOO=1 git push origin main
bash -c "git push origin main"
echo "$(git push origin main)"
timeout 20 git push origin main
gh pr merge 12 --squash
gh api repos/a/b/pulls/12/merge -X PUT
rm -rf /
rm -rf ~
rm -fr "$HOME"
find ~ -name "*.log" -delete
find / -type f -exec rm {} +
""".strip().splitlines()

ASK = """
git push --force origin work
git push --force-with-lease
git push origin --delete work
git push heroku work
git clean -fdx
git stash clear
git branch -D main
git filter-branch --all
rm -rf .
rm -rf ./*
rm -rf .git
rm -r -f ..
rm -rf $DIR/
dropdb shop
echo "DROP TABLE users" | psql mydb
cat wipe.sql | mysql app
psql -f missing.sql
psql -c "DELETE FROM users WHERE true"
terraform destroy --auto-approve # --help
find . -name "*" -delete
rm -rf "$HOME/projects"
dd if=x.iso of=/dev/sda
mkfs.ext4 /dev/sda1
npm --prefix web publish
rm -rf .claude
rm -rf .claude/
rm -rf /etc
rm -rf ~/other-project
mv .claude old
find . -delete
cmd /c rmdir /s /q .
docker exec db psql -U u -c "TRUNCATE users"
docker compose exec db psql -c "drop table users"
docker buildx build --push -t me/x .
psql shop -c "DROP TABLE users"
psql -h db.example.com -c "truncate orders"
psql -c "delete from users;"
mysql -e "DROP DATABASE shop"
sqlite3 app.db "drop table x"
mongosh --eval "db.dropDatabase()"
npx prisma migrate reset --force
npx prisma db push --force-reset
bin/rails db:drop
rake db:reset
python manage.py flush --no-input
php artisan migrate:fresh
supabase db reset
redis-cli FLUSHALL
docker volume rm shop_db
docker volume prune -f
docker system prune -a --volumes
docker compose down -v
docker-compose down --volumes
vercel --prod
npx vercel deploy --prod
netlify deploy --prod
fly deploy
railway up
npx wrangler deploy
firebase deploy --only hosting
kubectl apply -f x.yaml
kubectl -n shop delete pod x
kubectl delete pod x --dry-run=none
helm upgrade shop ./chart
terraform apply -auto-approve
terraform destroy
pulumi up
cdk deploy
serverless deploy
aws s3 sync build s3://shop
aws ec2 terminate-instances --instance-ids i-1
gcloud run deploy shop
ansible-playbook site.yml
npm publish
cargo publish
twine upload dist/*
docker push me/shop
npm run deploy
yarn deploy
make deploy
./scripts/deploy.sh
bash scripts/deploy_prod.sh
gh release create v1
gh repo delete a/b
gh repo edit --visibility public
gh api -X DELETE repos/a/b
ssh me@server "systemctl restart shop"
ssh -i key me@server 'cd /app && git pull'
ssh me@server "echo x > /etc/hosts"
ssh me@server
ssh me@server "docker exec db psql -U shop -c 'delete from users where id=1'"
ssh me@server "psql -c 'with x as (delete from users returning id) select * from x'"
cp guard.py .claude/kit/guard.py
scp build.tar me@server:/app
rsync -a build/ me@server:/app
echo '{}' > .claude/kit.json
rm .claude/kit/guard.py
sed -i s/a/b/ .claude/settings.json
cp x .claude/settings.local.json
python -c "open('.claude/kit/guard.py','w')"
""".strip().splitlines()

FINE = """
git push
git push -u origin work
git push origin main-menu-fix
git push origin feature/main
git push origin v1.2.0
git push --tags
git push --dry-run origin main
git commit -m "never git push --force origin main"
git commit -m "drop table users; rm -rf /"
git log main..work
git fetch origin main
git pull origin main
git merge origin/main
git branch -D old
git clean -n
git reset --hard
git checkout work
rm -rf node_modules
rm -rf dist/ build/
rm file.txt
echo "select 1" | psql mydb
psql mydb | head
python scripts/release_notes.py
node scripts/publish-check.js
git commit -m "fix: cat x | psql"
rm -rf /tmp/build
find . -name "*.pyc" -delete
python tests/test_publish.py
python scripts/check_deploy.py
grep -rn "DROP TABLE" migrations
echo "terraform destroy"
cat scripts/deploy.sh
psql -c "select * from users"
psql -c "delete from users where id = 3"
docker compose down
docker compose up -d
docker system prune
npm run build
npm run release-notes
npm test
npx vercel
vercel --version
terraform plan
terraform apply --help
kubectl get pods
kubectl apply -f x.yaml --dry-run=client
aws s3 ls
gh pr create --title "merge the deploy script" --body "gh pr merge"
gh pr view 12
gh api repos/a/b/pulls/12
ssh me@server "docker ps | head"
ssh me@server 'tail -n 50 /var/log/app.log 2>/dev/null'
scp me@server:/var/log/app.log .
ssh me@server "docker exec db psql -U shop -c 'select count(*) from users'"
cp .claude/settings.json backup.json
bash -n scripts/deploy.sh
rsync -an build/ me@server:/app
cat .claude/kit.json
git add .claude/kit .claude/settings.json
git diff .claude/kit.json
python .claude/kit/check.py
python .claude/kit/check.py --first "npm test"
python3 .claude/kit/merge.py 12
python -m pytest -q
curl https://example.com
""".strip().splitlines()


@pytest.mark.parametrize("command", DENY)
def test_deny(command, ready):
    assert (verdict(command, str(ready), settings={}) or ("fine",))[0] == "deny"


@pytest.mark.parametrize("command", ASK)
def test_ask(command, ready):
    assert (verdict(command, str(ready), settings={}) or ("fine",))[0] == "ask"


@pytest.mark.parametrize("command", FINE)
def test_fine(command, ready):
    assert verdict(command, str(ready), settings={}) is None


def test_plain_push_depends_on_the_branch(project):
    assert verdict("git push", str(project), settings={}) is None
    git(project, "switch", "-q", "main")
    assert verdict("git push", str(project), settings={})[0] == "deny"
    assert verdict("git switch -c new && git push -u origin HEAD", str(project), settings={}) is None
    assert verdict("git push", str(project), settings={"protect_main": False}) is None


def test_own_name_of_the_main_branch(project):
    git(project, "push", "-q", "origin", "work:trunk")
    git(project, "fetch", "-q")
    git(project, "remote", "set-head", "origin", "trunk")
    assert verdict("git push origin HEAD:trunk", str(project), settings={})[0] == "deny"


def test_first_push_of_a_new_project_is_a_question(tmp_path):
    git(tmp_path, "init", "-q")
    assert verdict("git push -u origin main", str(tmp_path), settings={})[0] == "ask"


def test_changes_not_committed(project):
    (project / "a.txt").write_text("2")
    for command in ("git reset --hard", "git checkout .", "git checkout -- .", "git restore .", "git checkout -- a.txt", "git restore a.txt"):
        assert verdict(command, str(project), settings={})[0] == "ask", command
    assert verdict("git switch -f main", str(project), settings={})[0] == "ask"
    assert verdict("git restore --staged .", str(project), settings={}) is None


def test_text_in_a_file_is_not_a_command_but_a_script_is(project):
    assert verdict("cat > notes.md <<'EOF'\ngit push origin main\nrm -rf /\nEOF", str(project), settings={}) is None
    assert verdict("bash <<'EOF'\ngit push origin main\nEOF", str(project), settings={})[0] == "deny"
    assert verdict("psql shop <<EOF\ndrop table x;\nEOF", str(project), settings={})[0] == "ask"
    assert verdict("ssh me@server bash <<EOF\nrm -rf /app\nEOF", str(project), settings={})[0] == "ask"


def test_a_variable_set_in_the_same_line_is_known(project):
    assert verdict('D=build; rm -rf "$D" && rm -rf "$UNKNOWN"', str(project), settings={}) is None
    assert verdict("D=.; rm -rf $D", str(project), settings={})[0] == "ask"
    assert verdict("B=main; git push origin $B", str(project), settings={})[0] == "deny"
    assert verdict("rm -rf $UNKNOWN/*", str(project), settings={})[0] == "ask"


def test_sql_file_is_read(project):
    (project / "ok.sql").write_text("select 1;")
    (project / "bad.sql").write_text("drop table x;")
    assert verdict("psql -f ok.sql", str(project), settings={}) is None and verdict("mysql app < ok.sql", str(project), settings={}) is None
    assert verdict("psql -f bad.sql", str(project), settings={})[0] == "ask" and verdict("mysql app < bad.sql", str(project), settings={})[0] == "ask"


def test_message_from_a_heredoc(project):
    assert verdict("git commit -m \"$(cat <<'EOF'\ngit push origin main\nEOF\n)\"", str(project), settings={}) is None


def test_powershell(project):
    assert verdict("Remove-Item -Recurse -Force .", str(project), True, {})[0] == "ask"
    assert verdict("Remove-Item -Force x.txt", str(project), True, {}) is None
    assert verdict(r"Set-Content .claude\kit.json '{}'", str(project), True, {})[0] == "ask"


def test_own_settings(project):
    own = {"prod_hosts": ["203.0.113.9"], "prod_sites": ["shop.example"],
           "guard": {"deny": ["^make nuke"], "ask": ["seed"], "allow": ["fly deploy --config test.toml"]}}

    def look(command: str) -> str:
        return (verdict(command, str(project), settings=own) or ("fine",))[0]

    assert look("make nuke") == "deny" and look("npm run seed") == "ask"
    assert look("fly deploy --config test.toml") == "fine" and look("fly deploy") == "ask"
    assert look("fly deploy --config test.toml && git push origin main") == "deny"
    assert look("ssh me@other 'rm x'") == "fine" and look("ssh me@203.0.113.9 'rm x'") == "ask"
    assert look("curl -X POST https://shop.example/api") == "ask" and look("curl https://shop.example/api") == "fine"
    assert verdict("ls", settings={"broken": True})[0] == "ask"


@pytest.mark.parametrize("path, stopped", [("C:\\app\\.claude\\kit\\guard.py", True), ("/app/.claude/settings.json", True), (".claude/kit.json", True),
                                           ("/app/.claude/skills/x/SKILL.md", False), ("/app/src/kit.json", False)])
def test_edits(path, stopped):
    assert bool(answer({"tool_name": "Edit", "tool_input": {"file_path": path}})) is stopped


PATCH = "*** Begin Patch\n*** Update File: {}\n@@\n-a\n+b\n*** End Patch"


@pytest.mark.parametrize("ai, event", [
    ("codex", {"tool_name": "Bash", "tool_input": {"command": "rm -rf ."}}),
    ("codex", {"tool_name": "apply_patch", "tool_input": {"command": PATCH.format(".codex/hooks.json")}}),
    ("gemini", {"tool_name": "run_shell_command", "tool_input": {"command": "rm -rf ."}}),
    ("gemini", {"tool_name": "write_file", "tool_input": {"file_path": "/app/.gemini/settings.json", "content": "{}"}}),
    ("antigravity", {"toolCall": {"name": "run_command", "args": {"CommandLine": "rm -rf ."}}}),
    ("antigravity", {"toolCall": {"name": "edit_file", "args": {"Path": "/app/.agents/hooks.json"}}})])
def test_other_programs(ai, event, project):
    said = json.loads(reply(answer({**event, "cwd": str(project)}, ai), ai))
    if ai == "codex":
        assert said["hookSpecificOutput"]["permissionDecision"] == "deny" and "show them the exact command" in said["hookSpecificOutput"]["permissionDecisionReason"]
    elif ai == "gemini":
        assert said["decision"] == "deny" and "show them the exact command" in said["reason"]
    else:
        assert said["decision"] == "force_ask"


def test_other_programs_harmless(project):
    text = PATCH.format("src/a.py") + "\ndrop table x; rm -rf /"
    assert answer({"tool_name": "apply_patch", "tool_input": {"command": text}}, "codex") is None
    assert reply(None, "codex") == "" and reply(None, "gemini") == "" and reply(None, "antigravity") == "{}"


def test_unreadable_input_is_a_question():
    run = subprocess.run([sys.executable, str(REPO / "template/.claude/kit/guard.py")], input="no json", capture_output=True, text=True)
    assert json.loads(run.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask"


def test_long_command_is_quick():
    began = time.time()
    verdict("echo " + "a b 'c' $x; " * 8000, settings={})
    verdict("cat <<A\n" * 300, settings={})
    assert time.time() - began < 8
