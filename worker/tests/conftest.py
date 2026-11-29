"""The worker tests, like the backend's, run with no git configuration of this computer, as on a CI
runner: no global identity, signing, hooks or settings from ~/.gitconfig or the shell's environment
(git -c … passed down in GIT_CONFIG_PARAMETERS, e.g. safe.bareRepository)."""
import os

os.environ["GIT_CONFIG_GLOBAL"] = os.devnull
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
for name in ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT"):
    os.environ.pop(name, None)
