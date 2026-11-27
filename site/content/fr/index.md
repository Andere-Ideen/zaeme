---
title: La gestion d'association pour les associations suisses
menu: Accueil
description: Membres, factures QR, comptabilité et assemblée générale dans un logiciel libre. Toutes les données sous forme de fichiers dans un dépôt git.
order: 1
---

Zäme libère le comité des tâches administratives, qu'il s'agisse d'une fanfare, d'un club sportif, d'un chœur ou d'une association d'utilité publique. Les membres se connectent eux-mêmes, la caissière comptabilise avec des formulaires simples, et tout est enregistré en texte clair dans un dépôt git : traçable, conservé en sécurité et sans dépendance envers un fournisseur.

![L'aperçu du comité](/docs/screenshots/fr/02-dashboard-admin.png)

## Ce que Zäme sait faire

* **Membres** avec leur propre login : adresses, catégories, champs personnalisés, démission selon l'art. 70 CC, extrait des données selon l'art. 25 LPD.
* **Comptabilité** en partie double (beancount) avec le plan comptable PME. Les écritures ne sont jamais modifiées, mais extournées.
* **Factures QR**, rappels et import des fichiers bancaires (camt), qui attribue les paiements aux factures.
* **Assemblée générale** avec convocation, ordre du jour, votes et procès-verbal selon les règles de majorité du CC.
* **Modules optionnels** : notes de frais, dons avec attestation, ménages, budget, groupes et dates, événements avec inscription, inventaire, documents, salaires, connexion avec OpenID Connect et plus encore.
* **Quatre langues** : allemand, français, italien et anglais.

Toutes les fonctions sont présentées avec des images dans le [guide des fonctionnalités](/docs/FEATURES.fr.html). Ce qui distingue Zäme des autres solutions figure dans la [comparaison](/docs/COMPARISON.fr.html).

## Pour qui ?

* [Pour le comité](/fr/board.html) : membres, logins, assemblée générale, groupes et protection des données.
* [Pour la caisse](/fr/treasurer.html) : écritures, factures, import bancaire, notes de frais et comptes annuels.
* [Pour les membres](/fr/members.html) : son propre login, payer ses factures, les dates et ses propres données.

D'autres réponses se trouvent dans les [questions fréquentes](/fr/faq.html).

## Pourquoi git ?

Chaque modification est un commit avec nom et date. L'histoire de l'association reste ainsi complète et infalsifiable (OLICO, art. 958f CO). Une sauvegarde est un `git clone`, et l'association peut emporter ses données à tout moment.

## Logiciel libre

Zäme est publié sous la licence AGPL-3.0-or-later. Vous pouvez l'exploiter vous-même ou le faire héberger par un prestataire. La marche à suivre se trouve sous [Installer](/fr/install.html).
