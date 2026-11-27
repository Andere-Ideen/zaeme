---
title: Install
menu: Install
description: Run Zäme yourself with Docker Compose, or have a hosting service run it.
order: 2
---

Zäme runs on any server with Docker, even a small virtual server. One instance belongs to exactly one association.

## With Docker Compose

```bash
git clone https://gitlab.com/andere-ideen/zaeme.git && cd zaeme
cp .env.example .env          # set the address and the first admin login
docker compose up -d --build  # Zäme on http://localhost:8080
docker compose logs backend   # shows the invitation link for the first admin login
```

Then set up the association under *Administration → Settings* and switch on the features you need under *Administration → Modules*.

## Backup

The association's data is a git repository. Under *Administration → Data & backup* you download a `git bundle` or connect a remote repository, to which Zäme pushes every change.

## Try it

`zaeme demo --lang en` creates a demo association with sample data. The logins are `anna`, `beat`, `carla`, `dario` and `erika` with the password `demo-passwort-1`.

## More

* [README with every command](https://gitlab.com/andere-ideen/zaeme/-/blob/main/README.md)
* [Running Zäme for many associations (hosting)](https://gitlab.com/andere-ideen/zaeme/-/blob/main/docs/HOSTING.md)
* [Architecture](https://gitlab.com/andere-ideen/zaeme/-/blob/main/docs/ARCHITECTURE.md)
