---
title: Installer
menu: Installer
description: Exploiter Zäme soi-même avec Docker Compose ou le faire héberger par un prestataire.
order: 2
---

Zäme fonctionne sur tout serveur avec Docker, même sur un petit serveur virtuel. Une instance appartient à une seule association.

## Avec Docker Compose

```bash
git clone https://gitlab.com/andere-ideen/zaeme.git && cd zaeme
cp .env.example .env          # indiquer l'adresse et le premier login d'administration
docker compose up -d --build  # Zäme sur http://localhost:8080
docker compose logs backend   # affiche le lien d'invitation du premier login d'administration
```

Configurez ensuite l'association sous *Administration → Paramètres* et activez sous *Administration → Modules* les fonctions dont vous avez besoin.

## Sauvegarde

Les données de l'association sont un dépôt git. Sous *Administration → Données & sauvegarde*, vous téléchargez un `git bundle` ou connectez un dépôt distant vers lequel Zäme transmet chaque modification.

## Essayer

`zaeme demo --lang fr` crée une association de démonstration avec des données d'exemple. Les logins sont `anna`, `beat`, `carla`, `dario` et `erika` avec le mot de passe `demo-passwort-1`.

## En savoir plus (en anglais)

* [README avec toutes les commandes](https://gitlab.com/andere-ideen/zaeme/-/blob/main/README.md)
* [Exploitation pour de nombreuses associations (hébergement)](https://gitlab.com/andere-ideen/zaeme/-/blob/main/docs/HOSTING.md)
* [Architecture](https://gitlab.com/andere-ideen/zaeme/-/blob/main/docs/ARCHITECTURE.md)
