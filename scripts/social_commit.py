"""Persist generated copy and write-ahead receipts; never retries a social API call."""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def git(*args,check=True):return subprocess.run(['git',*args],cwd=ROOT,check=check,capture_output=True,text=True)
def main():
 message=sys.argv[1] if len(sys.argv)>1 else 'Refresh social drafts and newsletters'
 paths=['data/social','social/cards','briefings','index.html']
 watched=['data/social','articles','scripts/social.py','scripts/social_publish.py','.github/workflows/social.yml']
 base=git('rev-parse','HEAD').stdout.strip();git('add','--',*paths)
 if git('diff','--cached','--quiet',check=False).returncode==0:print('No social changes');return
 git('config','user.name','github-actions[bot]');git('config','user.email','41898282+github-actions[bot]@users.noreply.github.com');git('commit','-m',message)
 for attempt in range(3):
  git('fetch','origin','main')
  if git('diff','--quiet',base,'origin/main','--',*watched,check=False).returncode:raise SystemExit('Social inputs changed remotely; preserve newer main and reconcile before publishing')
  git('rebase','origin/main')
  if git('push','origin','HEAD:main',check=False).returncode==0:print('Social state persisted');return
 raise SystemExit('Could not persist social state. No API operation is retried by this helper.')
if __name__=='__main__':main()
