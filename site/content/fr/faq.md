---
title: Questions fréquentes
menu: FAQ
description: Réponses aux questions fréquentes sur Zäme, sur le coût, données, protection des données, comptabilité et exploitation.
order: 3
hidden: false
---

## Général

### À qui s'adresse Zäme ?

Aux associations suisses : fanfare, club sportif, chœur ou association d'utilité publique. Zäme est fait pour les membres du comité et les caissier·ère·s bénévoles, qui ne sont ni comptables ni informaticien·ne·s.

### Combien coûte Zäme ?

Zäme est un logiciel libre sous licence AGPL-3.0-or-later et ne coûte rien. Vous payez seulement votre serveur ou un service d'hébergement qui exploite Zäme pour vous.

### Quelles langues sont disponibles ?

Français, allemand, italien et anglais. Chaque personne choisit la langue dans la barre de menu ; factures, rappels et e-mails sont rédigés dans la langue que le membre a choisie pour les lettres et e-mails, sinon dans celle de l'association.

### Zäme fonctionne-t-il sur téléphone ?

Oui. L'interface s'adapte à l'écran, et le menu se trouve derrière le bouton ☰.

![Zäme sur téléphone](/docs/screenshots/fr/18-mobile.png)

### Où en est Zäme ?

Zäme est jeune et activement développé. Ce qu'il fait aujourd'hui est décrit dans le [guide des fonctionnalités](/docs/FEATURES.fr.html).

### Y a-t-il du support ?

Zäme est un logiciel libre. Le code source, les questions et les signalements d'erreurs se trouvent dans le [projet GitLab](https://gitlab.com/andere-ideen/zaeme). Si un service d'hébergement exploite votre Zäme, adressez-vous d'abord à lui.

## Données & sécurité

### Où sont nos données ?

Dans un seul répertoire de fichiers texte, sur votre serveur ou celui du service d'hébergement. Ce répertoire est aussi un dépôt git : chaque modification est un commit avec la personne et l'heure.

### Qu'est-ce que git, et dois-je le comprendre ?

git est un programme qui conserve chaque version des fichiers. Vous n'avez pas besoin de le comprendre : Zäme enregistre lui-même chaque modification. Seule la personne qui exploite le serveur s'en occupe.

### Comment fonctionne la sauvegarde ?

Sous *Administration → Données & sauvegarde*, le ou la caissier·ère ou un·e administrateur·trice télécharge en un clic un seul fichier avec tout l'historique. Un·e administrateur·trice peut aussi y indiquer un dépôt git distant privé, vers lequel Zäme transmet chaque modification. Plus de détails sous [Données, sauvegarde et partage](/docs/FEATURES.fr.html#donnees-sauvegarde-et-partage).

### Pouvons-nous emporter nos données ?

Oui, à tout moment. Les livres sont au format ouvert beancount, les membres et les paramètres sont de simples fichiers YAML. Vous n'êtes lié·e·s à aucun fournisseur.

### Qui voit les données des membres ?

Un membre simple ne voit et ne modifie que ses propres données. Le comité, le ou la caissier·ère, le ou la vérificateur·trice des comptes et l'administrateur·trice voient ce dont leur rôle a besoin : le ou la vérificateur·trice des comptes, par exemple, tous les livres, mais pas la liste des membres. Le serveur vérifie les droits à chaque requête, pas seulement l'interface.

### Comment Zäme respecte-t-il la protection des données (LPD) ?

Chaque membre télécharge sous *Mes données* tout ce qui est enregistré à son sujet (art. 25 LPD). Les mots de passe ne sont stockés que hachés, le journal des événements ne contient que des numéros de membre, et avec le module Événements, les inscriptions des invité·e·s sont effacées automatiquement quelques jours après l'événement. La connexion à deux facteurs est proposée à qui le souhaite.

## Comptabilité

### Avons-nous besoin d'un·e comptable ?

Non. Le ou la caissier·ère saisit recettes et dépenses dans des formulaires simples ; Zäme comptabilise en partie double en arrière-plan. Les comptes annuels s'impriment, et le ou la vérificateur·trice des comptes a accès en lecture à tous les livres.

### Zäme respecte-t-il les règles comptables suisses ?

Zäme est construit pour cela : chaque écriture avec une pièce numérotée (art. 957a CO), extourne au lieu de suppression, conservation pendant 10 ans (art. 958f CO) et un historique inaltérable dans git (Olico). Les détails se trouvent dans le [cadre juridique](/docs/FEATURES.fr.html#le-cadre-juridique-en-bref). Ce n'est pas un conseil juridique.

### Les membres peuvent-ils payer avec TWINT ?

Oui, avec le module TWINT. L'association crée gratuitement le code QR ou le lien de paiement dans le portail TWINT ou avec l'offre TWINT pour les associations, de préférence un par groupe, événement ou usage. TWINT prélève une commission par paiement. Zäme affiche le code sur la page du groupe ou de l'événement et comme affiche. La caisse comptabilise les versements de TWINT par code avec commission et projet. Zäme ne peut pas créer lui-même de codes TWINT.

## Exploitation

### Pouvons-nous reprendre notre liste de membres d'Excel ?

Oui. Enregistrez la liste en *CSV UTF-8* avec les colonnes de l'export CSV. La personne qui exploite le serveur l'importe avec la commande `zaeme import-members`. L'application web n'a pas d'import. Voir [Gérer les membres](/docs/FEATURES.fr.html#gerer-les-membres).

### Devons-nous configurer l'e-mail ?

Non : l'e-mail est un module optionnel et demande un serveur de messagerie (SMTP). Sans e-mail, tout fonctionne par impression : factures QR et rappels en lettres PDF.

### Pouvons-nous désactiver des fonctions ?

Oui. Les membres et la comptabilité sont toujours là ; tout le reste sont des modules optionnels sous *Administration → Modules*. Désactiver n'efface rien : les données reviennent dès que le module est réactivé. Voir [Modules](/docs/FEATURES.fr.html#modules).

### Plusieurs associations peuvent-elles partager un Zäme ?

Non. Chaque association a son propre Zäme, avec ses données et ses accès. Un service d'hébergement peut toutefois en exploiter beaucoup côte à côte. Comment exploiter Zäme vous-même : [Installer](/fr/install.html).
