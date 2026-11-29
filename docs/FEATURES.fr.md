# Zäme – Guide des fonctionnalités

Comment gérer une association suisse avec Zäme : membres, comptabilité, QR-factures et comptes annuels, pour le comité, le·la caissier·ère et chaque membre.

**AGPL-3.0** `DE · FR · IT · EN` `Beancount + git` `19 modules optionnels` `Prêt pour Docker`
{: .badges }

[English](FEATURES.md) · [Deutsch](FEATURES.de.md) · **Français** · [Comparaison](COMPARISON.fr.md)
{: .lang }

[TOC]

## Aperçu

Zäme (« ensemble » en suisse allemand) est une gestion associative pour les associations suisses.
Les membres et la comptabilité sont toujours là ; tout le reste est un [module](#modules) que vous
activez quand vous en avez besoin. Tout est un fichier texte, rangé dans le dossier où il a sa place : aucune base de données ni structure imposée, les données sont simplement à vous. Zäme les garde dans git : chaque modification est un instantané, et chacun s'appuie sur le précédent. Facile à vérifier, difficile à falsifier. Le logo, un **Z formé d'une chaîne**, le dit.

Ce guide montre comment utiliser Zäme. Ce que fait chaque module en détail (paramètres, données,
droits, limites) se trouve dans son propre README (en anglais), lié à la fin de chaque section.

| Domaine | À quoi il sert |
|---|---|
| [Membres](#gerer-les-membres) | registre des membres, catégories, champs supplémentaires, export CSV |
| [Libre-service](#libre-service-pour-les-membres) | les membres tiennent leurs données à jour, voient leurs factures, démissionnent en ligne |
| [Rôles](#roles-et-droits) | comité, caisse, vérification des comptes, administration ; connexion à deux facteurs au choix |
| [Comptabilité](#comptabilite) | recettes et dépenses avec justificatifs, partie double en dessous, projets |
| [Comptes annuels](#comptes-annuels-et-cloture) | compte de résultat, bilan, clôture annuelle, budget |
| [Factures](#factures-et-qr-facture) | cotisations avec QR-facture suisse, rappels, import bancaire, e-mail |
| [Demande d'adhésion](#demande-dadhesion-en-ligne) | un formulaire public pour adhérer |
| [Groupes](#groupes-et-dates) | groupes de travail, messages, séances, sondages de dates, calendrier |
| [Événements](#evenements) | événements avec inscription, aussi pour les non-membres |
| [Carnets d'adresses](#carnets-dadresses) | un carnet d'adresses vCard par groupe, au choix sur un serveur CalDAV/CardDAV |
| [Assemblée générale](#assemblee-generale) | ordre du jour, convocation, présence, votes, procès-verbal |
| [Notes de frais](#notes-de-frais) | les membres décomptent frais et travail, la caisse paie avec un fichier pain.001 |
| [Ménages](#menages) | une facture de cotisation par famille |
| [Dons](#dons) | dons par donateur·trice et attestation de dons annuelle |
| [TWINT](#twint) | codes TWINT par usage, versements comptabilisés par code |
| [Engagements et salaires](#engagements-et-salaires) | décomptes de salaire avec les assurances sociales suisses pour quelques employé·e·s |
| [Inventaire](#inventaire) | ce que possède l'association et qui l'a emprunté |
| [Documents](#documents) | statuts, règlements et procès-verbaux avec toutes leurs versions |
| [Jetons API](#jetons-api) | accès en lecture seule pour d'autres programmes |
| [Données et sauvegarde](#donnees-sauvegarde-et-partage) | chaque modification est un commit git, sauvegarde en un clic |

L'interface parle **français, allemand, italien et anglais** (sélecteur DE · FR · IT · EN dans la
barre de menu ; les textes italiens n'ont pas été relus par une personne de langue maternelle). Les
captures d'écran proviennent de l'association de démonstration : tous les noms sont fictifs.

> **Essayez vous-même :** `zaeme demo ~/zaeme-demo --lang fr && zaeme serve ~/zaeme-demo`, puis
> `npm run dev` dans `frontend/` et ouvrez http://localhost:5173. Connectez-vous avec `anna`
> (administratrice et comité), `beat` (caissier), `carla` (vérificatrice des comptes), `dario` ou
> `erika` (membres d'un même ménage), mot de passe `demo-passwort-1`.

## Connexion

![Page de connexion](screenshots/fr/01-login.png "Les membres se connectent avec leur nom d'utilisateur ou leur adresse e-mail.")

* Les membres se connectent avec leur **nom d'utilisateur ou leur adresse e-mail**. Il n'y a pas
  d'inscription libre.
* **Créer un accès** (administrateur·trice) : sur la page du membre, carte **Accès**, choisissez un
  nom d'utilisateur et d'éventuels rôles supplémentaires. Zäme envoie l'invitation par e-mail ou
  affiche une seule fois un lien personnel, à transmettre. Le lien ne sert qu'une fois et vaut
  14 jours.
* Un **mot de passe** compte au moins 10 caractères et pas seulement des minuscules.
* **Mot de passe oublié ?** envoie un lien par e-mail, valable deux heures. Sans e-mail, un·e
  administrateur·trice crée un nouveau lien de réinitialisation sur la page du membre.
* **Connexion à deux facteurs** (facultative) : sous *Changer le mot de passe*, ajoutez un code d'une
  application d'authentification. Imprimez ou enregistrez les huit **codes de secours** : ils ne
  sont affichés qu'une fois. Si quelqu'un perd téléphone et codes, un·e administrateur·trice la
  réinitialise sous *Administration → Accès*.
* Après plusieurs tentatives échouées, la connexion est bloquée pendant 15 minutes. Une connexion
  dure environ 8 heures. Un nouveau mot de passe déconnecte toutes les autres sessions de l'accès.

Détails : [Core](../backend/src/zaeme/core/README.md)

### Connexion avec OpenID Connect

![Connexion avec OpenID Connect](screenshots/fr/49-oidc.png "L'adresse du service de connexion, l'ID client et le secret, et les adresses à enregistrer auprès du service.")

Avec ce module, les membres se connectent avec le compte d'un service de connexion (Keycloak,
Authentik, Nextcloud, Microsoft, Google, ou le service d'hébergement qui exploite Zäme). Les rôles et
les droits restent dans Zäme.

1. Un·e administrateur·trice enregistre Zäme auprès du service (la page indique les adresses à
   saisir) et remplit **Administration → Connexion avec OpenID Connect** : l'adresse du service,
   l'ID client et le secret.
2. **Tester la connexion**.
3. Chaque membre associe une fois son accès sous **Mes données → Connexion avec …**. Dès lors, la
   page de connexion propose **Se connecter avec *nom***.

Au choix, la première connexion associe les accès par adresse e-mail, et les accès associés peuvent
être limités au service (connexion par mot de passe désactivée).

Détails : [Connexion avec OpenID Connect](../backend/src/zaeme/modules/oidc/README.md)

### L'aperçu

![Aperçu pour un membre du comité](screenshots/fr/02-dashboard-admin.png "L'aperçu s'adapte aux rôles de la personne connectée.")

La page d'accueil (**Aperçu**) montre ce qui compte pour vous : votre adhésion et vos factures
ouvertes ; pour le comité, les chiffres des membres, les demandes et les démissions en cours ; pour
la caisse et la vérification, les soldes, le résultat de l'année et les créances ouvertes. Les
modules ajoutent leurs cartes : vos prochaines séances et assemblée, les notes de frais ouvertes,
les salaires à verser, le matériel emprunté, les nouveaux documents.

## Libre-service pour les membres

![Mes données](screenshots/fr/03-me.png "« Mes données » : les membres tiennent leurs coordonnées à jour et voient leurs factures.")

Chaque membre avec un accès peut, sous **Mes données** :

* mettre à jour ses coordonnées, la **langue des lettres et e-mails** et, pour les remboursements de
  frais, son IBAN ;
* voir son adhésion, son ménage et son accès (seul le comité les modifie) ;
* ouvrir ses **factures** avec la section paiement QR ;
* changer son mot de passe et activer la connexion à deux facteurs ;
* cocher *Pas de circulaires par e-mail* ;
* voir ce que les modules lui montrent : groupes, notes de frais, matériel emprunté, documents,
  attestations de dons, décomptes de salaire ;
* **exporter toutes ses données** dans un fichier (droit d'accès, art. 25 LPD). L'export contient
  tout ce qui est enregistré sur le membre, aussi les notes internes du comité : n'y écrivez que ce
  que vous pourriez montrer au membre ;
* **démissionner**.

Détails : [Core](../backend/src/zaeme/core/README.md)

### Démission selon l'art. 70 CC

![Démissionner](screenshots/fr/04-resign.png "Avant de confirmer, le membre voit quand la démission prend effet.")

Un membre peut toujours démissionner avec un **préavis de six mois pour la fin de l'année**
(art. 70 al. 2 CC) ; les statuts peuvent raccourcir le préavis, pas l'allonger. Zäme affiche la date
d'effet avant que le membre confirme :

| Annoncée le | Préavis | Effet |
|---|---|---|
| 30 juin 2026 | 6 mois | 31 déc. 2026 |
| 1er juillet 2026 | 6 mois | 31 déc. 2027 |
| n'importe quel jour | 0 mois | le jour même |

Le préavis et l'exercice se règlent dans les **Paramètres**. À la date d'effet, le statut passe de
lui-même à *Sorti·e*.

### Ce qu'un membre ne voit pas

![Accès refusé](screenshots/fr/19-forbidden.png "Un simple membre qui ouvre la liste des membres obtient « Accès refusé ».")

Un simple membre ne voit et ne modifie **que ses propres données**. Les pages sans droit ne figurent
pas dans le menu, et les ouvrir par leur adresse donne **Accès refusé** : le serveur contrôle chaque
action.

Le menu montre **Aperçu**, **Mes données** et les pages de l'association (AG, Documents, Groupes,
Dates, Événements, Carnets d'adresses, selon les modules activés). Le comité, la caisse, la
vérification et l'administration obtiennent les rubriques **Association**, **Membres**,
**Finances** et **Administration**. Sur un téléphone, le menu est derrière le bouton ☰.

![Vue mobile](screenshots/fr/18-mobile.png "Sur un téléphone, le menu se replie derrière le bouton ☰.")

## Rôles et droits

Chaque accès appartient à un membre et a le rôle **Membre**. D'autres rôles ajoutent des droits :

| Droit | Membre | Comité | Caisse | Vérification | Administration |
|---|:-:|:-:|:-:|:-:|:-:|
| Propres données, propres factures, export, démission | ✓ | ✓ | ✓ | ✓ | ✓ |
| Voir la liste des membres | | ✓ | ✓ | | ✓ |
| Créer et modifier des membres | | ✓ | | | ✓ |
| Lire la comptabilité et les rapports | | ✓ | ✓ | ✓ | ✓ |
| Comptabiliser, facturer, saisir les paiements, clôturer l'année | | | ✓ | | ✓ |
| Sauvegarde et synchronisation git | | | ✓ | | ✓ |
| Groupes, circulaires, assemblée générale, inventaire, documents, événements | | ✓ | | | ✓ |
| Carnet d'adresses de tous les membres, jetons API | | ✓ | ✓ | | ✓ |
| Voir les salaires | | | ✓ | ✓ | ✓ |
| Établir les salaires | | | ✓ | | ✓ |
| Accès, rôles, paramètres, modules | | | | | ✓ |

![Accès et rôles](screenshots/fr/15-logins-roles.png "« Accès & rôles » : les administrateurs attribuent les rôles par des cases à cocher.")

* Le·la **vérificateur·trice des comptes** lit toute la comptabilité et tous les rapports, mais ne
  modifie rien et ne voit pas la liste des membres.
* Les responsables de groupe gèrent leur propre groupe et ses événements.
* Le dernier accès administrateur actif ne peut pas être retiré. Décocher *Actif* met fin à un accès
  tout de suite.
* *Accès & rôles* explique chaque rôle pour les modules activés.

Chaque README de module liste ses propres droits. Détails : [Core](../backend/src/zaeme/core/README.md)

## Gérer les membres

![Liste des membres](screenshots/fr/05-members.png "Liste des membres avec recherche, filtres par statut et catégorie, et export CSV.")

**Membres** liste les membres actuels ; filtrez par statut et catégorie, cherchez par nom, lieu,
e-mail ou champ supplémentaire.

* **Ajouter un membre** (comité) : *+ Ajouter un membre* ; seuls le prénom et le nom sont
  obligatoires. Chaque adresse e-mail appartient à un seul membre, car elle sert aussi de nom de
  connexion.
* **Modifier** sur la page du membre : données personnelles, catégorie, statut, dates, fonction,
  notes internes, *Pas de rappels*.
* **Export CSV** télécharge tous les membres de tous les statuts ; il s'ouvre dans Excel.
* **Importer** une fois de nombreux membres : la personne qui exploite le serveur utilise
  `zaeme import-members` avec un fichier CSV dans les colonnes de l'export. L'application web n'a pas
  d'import.
* La page du membre montre aussi l'accès, les factures (et *Établir une facture individuelle* pour
  la caisse) et les 20 dernières modifications avec leur auteur·e.

![Page d'un membre](screenshots/fr/06-member-detail.png "Page du membre : données personnelles, adhésion, accès, factures et historique des modifications.")

**Statuts :** Adhésion demandée · Membre · Démission annoncée · Sorti·e · Exclu·e · Décédé·e ·
Externe (non membre, voir [Notes de frais](#decompter-du-travail-personnes-externes)).

**Supprimer** les données d'un ancien membre n'est possible qu'après le **délai de conservation**
(par défaut 5 ans après la date de sortie, art. 61a CC) ; saisissez la date de sortie aussi pour les
membres exclus ou décédés. *Supprimer les données personnelles* apparaît alors sur la page du membre.
Les écritures et les pièces restent, car la comptabilité est conservée 10 ans.

Détails : [Core](../backend/src/zaeme/core/README.md)

### Champs supplémentaires pour les membres

Sous **Paramètres → Champs supplémentaires pour les membres**, l'administrateur·trice ajoute des
champs comme *Instrument* ou *Taille de t-shirt* (texte, nombre, date ou choix). Chaque champ est
*comité seulement*, *visible* par le membre, ou *visible et modifiable* par le membre. Les champs
apparaissent sur la page du membre et dans l'export CSV. Retirer un champ garde les valeurs déjà
saisies.

### Ménages

![Ménages](screenshots/fr/32-households.png "Les membres qui vivent ensemble reçoivent une seule facture de cotisation, adressée à leur personne de contact.")

Le module **Ménages** relie les membres qui vivent ensemble : la facturation des cotisations envoie
**une facture à la personne de contact du ménage**.

1. Sur la page d'un membre ou sous *Membres → Ménages*, cliquez sur *Créer un ménage*.
2. Ajoutez les autres membres sur la page du ménage et choisissez le contact.
3. Au choix : marquez une catégorie **par ménage** (*Paramètres → Catégories de membres &
   cotisations*), par exemple une adhésion famille ; sa cotisation compte alors une fois par ménage.

Les autres membres voient les factures du ménage en lecture seule. Retirer un membre garde
l'historique.

Détails : [Ménages](../backend/src/zaeme/modules/households/README.md)

### Inventaire

![Inventaire](screenshots/fr/38-inventory.png "Le matériel de l'association avec catégorie, valeur et qui l'a emprunté.")

Le module **Inventaire** tient les instruments, costumes et le matériel sous *Membres → Inventaire*.

* **Ajouter un objet** avec nom, catégorie, numéro de série, valeur et emplacement.
* **Le prêter** sur sa page : choisissez le membre et la date. *Enregistrer le retour* quand il
  revient ; les prêts précédents restent listés.
* **Mettre hors service** un objet vendu ou perdu, au lieu de le supprimer.

Les membres voient leurs propres prêts sous *Mes données*. L'inventaire n'est pas la comptabilité :
comptabilisez un achat comme d'habitude.

Détails : [Inventaire](../backend/src/zaeme/modules/inventory/README.md)

## Comptabilité

![Vue d'ensemble de la comptabilité](screenshots/fr/07-finance.png "Les soldes de tous les comptes de l'exercice et les dernières écritures.")

La comptabilité est une vraie comptabilité en partie double au format ouvert
[beancount](https://beancount.github.io/), mais au quotidien vous ne saisissez qu'une **recette** ou
une **dépense**. La plupart des associations n'ont besoin que d'une comptabilité simplifiée
(art. 957 al. 2 CO) ; le bilan et le compte de résultat en découlent d'eux-mêmes.

Détails : [Core](../backend/src/zaeme/core/README.md)

### Saisir une écriture

![Saisir une dépense](screenshots/fr/08-book-expense.png "Une dépense : date, montant, texte, le compte qui a payé et le type de dépense, avec un justificatif.")

| Formulaire | Demande | Usage typique |
|---|---|---|
| **Recette** | compte de trésorerie + type de recette | dons, recettes d'événements, subventions |
| **Dépense** | compte de trésorerie + type de dépense | loyer, matériel, frais bancaires |
| **Écriture de transfert** | compte au débit + compte au crédit | soldes d'ouverture, caisse vers la banque |

* Tapez les montants à la suisse : `1'234.50` ou `12,30`.
* Joignez le **justificatif** : un PDF ou une photo de téléphone (jusqu'à 15 Mo). Les photos sont
  réduites et leurs données de localisation retirées. Les fichiers HEIC d'iPhone sont refusés :
  envoyez un JPG ou un PDF.
* **Comptabiliser & suivante** enregistre et ouvre un formulaire vide. Un 📎 dans le journal marque
  les écritures avec justificatif.

### Pièces, extournes et grand livre

![Pièce comptable](screenshots/fr/10-voucher.png "Chaque écriture est une pièce numérotée avec débit, crédit et qui l'a saisie.")

* Chaque écriture reçoit un **numéro de pièce** (`2026-0001`, `2026-0002` …).
* Les écritures ne sont **jamais modifiées ni supprimées**. Corrigez une erreur avec **Extourner**
  (indiquez un motif et une date), puis comptabilisez à nouveau correctement. La comptabilité reste
  ainsi vérifiable (art. 957a CO).
* Une écriture qui casserait la comptabilité (déséquilibrée, compte inconnu, période clôturée) est
  refusée.

![Grand livre d'un compte](screenshots/fr/09-account-ledger.png "Grand livre d'un compte avec solde d'ouverture et solde courant.")

Le **Journal** liste les écritures d'une année ; choisissez un compte pour voir son grand livre avec
le solde courant. Les deux s'exportent en CSV.

### Plan comptable

Le plan par défaut suit le **plan comptable PME** suisse (1xxx actifs, 2xxx passifs et capital,
3xxx produits, 4xxx–6xxx charges). Ouvrez de nouveaux comptes sous **Plan comptable**. Les créances
sont tenues automatiquement par membre. *Caisse* (1000) et *Banque* (1020) sont les comptes de
trésorerie proposés dans les formulaires de recette et de dépense.

### Projets (centres de coûts)

![Projets](screenshots/fr/33-projects.png "Produits, charges et résultat par projet pour l'exercice.")

Un projet est tout ce dont vous voulez voir le résultat à part : la fête d'été, la section junior,
un fonds.

1. Créez-le sous *Comptabilité → Projets*.
2. Choisissez-le dans le champ **Projet** lors d'une écriture, de l'import d'une ligne bancaire ou de
   l'approbation d'une note de frais.
3. *Comptabilité → Projets* et les comptes annuels montrent produits, charges et résultat par projet.

Un projet erroné se corrige sur la pièce avec **Changer de projet**. Un projet terminé se ferme
(décochez *actif*) ; il reste dans les rapports.

## Factures et QR-facture

![Factures](screenshots/fr/11-invoices.png "Les factures ouvertes ou toutes, et la facturation annuelle des cotisations.")

Le module **Cotisations des membres** facture les membres avec une QR-facture suisse et suit les
paiements. Le statut d'une facture découle de la comptabilité : **ouverte**, **en retard**,
**partiellement payée**, **payée** ou **extournée**.

Détails : [Cotisations des membres](../backend/src/zaeme/modules/invoices/README.md)

### Les cotisations en un clic

1. Cliquez sur **Facturer les cotisations**.
2. Choisissez la période (`2026`, ou `2025/26`), la date de facture, l'échéance et les catégories.
3. Zäme facture chaque membre actuel de ces catégories à la cotisation de la catégorie. Relancer
   pour la même période ignore les membres déjà facturés.

Une catégorie à cotisation 0 (membres d'honneur) ne reçoit pas de facture. Pour une facture isolée
(une sortie, un cours), utilisez *Établir une facture individuelle* sur la page du membre. Avec le
module Ménages, un ménage reçoit une facture adressée à son contact.

**Annuler :** une facture n'est jamais supprimée. Ouvrez son écriture et cliquez sur **Extourner**
avec un motif ; la facture est alors *extournée*.

### Section paiement QR

![Facture avec QR-facture](screenshots/fr/12-invoice-qr.png "Facture avec QR-facture suisse. Les membres voient la même page pour leurs propres factures.")

* La section paiement suit le standard suisse de la QR-facture, en CHF ou en EUR, avec un IBAN ou un
  QR-IBAN.
* Elle a besoin de l'adresse et de l'IBAN de l'association dans les **Paramètres** ; d'ici là, la
  liste des factures avertit.
* Les membres ouvrent leurs propres factures sous **Mes données** et paient en scannant le code.
* **Saisir un paiement** sur la facture comptabilise un paiement reçu ; modifiez le montant pour un
  paiement partiel. Avec l'import bancaire, cela se fait tout seul.

### Lettres PDF et impression groupée

![Lettre PDF](screenshots/fr/21-invoice-pdf.png "Lettre PDF pour enveloppe à fenêtre, avec la section paiement QR en bas.")

* **PDF** sur une facture donne une lettre A4 pour enveloppe à fenêtre suisse, avec la section QR à
  détacher, dans la langue du membre.
* **Imprimer les factures ouvertes (PDF)** réunit toutes les factures ouvertes dans un seul PDF, trié
  par NPA. Avec l'e-mail activé, il ne contient que les lettres des membres sans adresse e-mail.
* Chaque facture est aussi archivée une fois telle qu'émise : **Original** ouvre cette copie.

### Rappels

![Rappels](screenshots/fr/20-reminders.png "Les factures en retard avec leur prochain niveau et les frais.")

Le module **Rappels** liste les factures en retard sous **Factures → Rappels**.

1. Cochez les factures et choisissez la date.
2. Cliquez sur **Créer les rappels** : Zäme ajoute les éventuels frais à la facture, fixe un nouveau
   délai et vous donne les lettres dans un seul PDF (ou les envoie par e-mail si une adresse est
   connue).

Les niveaux, délais et frais se règlent dans les **Paramètres** (par défaut un rappel gratuit, puis
des frais de 5.00 et 10.00). Les membres marqués *Pas de rappels* sont ignorés. Ne facturez des frais
que si les statuts ou le règlement des cotisations les prévoient.

Détails : [Rappels](../backend/src/zaeme/modules/reminders/README.md)

### Import bancaire

![Import bancaire](screenshots/fr/30-bank.png "Téléversez un fichier camt de n'importe quel e-banking suisse et vérifiez les propositions avant de comptabiliser.")

Avec le module **Import bancaire**, la caisse comptabilise le relevé bancaire au lieu de le taper.

1. Téléchargez le relevé (XML camt.053, camt.054 ou camt.052) depuis l'e-banking.
2. Téléversez-le sous *Comptabilité → Importer un fichier bancaire*.
3. Vérifiez la proposition pour chaque ligne : un **paiement de facture** (trouvé par sa référence
   QR, son numéro ou le montant et le nom), le **versement** d'une note de frais ou d'un décompte de
   salaire, ou une **autre écriture** sur le compte que vous choisissez. Les lignes déjà importées
   sont ignorées.
4. Cochez les lignes et comptabilisez-les. Le fichier est conservé comme pièce.

Des remarques signalent les paiements partiels, les paiements en trop et les factures déjà payées.

Détails : [Import bancaire](../backend/src/zaeme/modules/bank/README.md)

### Envoi par e-mail

Quand le serveur a un serveur de messagerie configuré, le module **E-mail** envoie ce que Zäme
imprime sinon : factures (*Envoyer les factures ouvertes par e-mail*), rappels, invitations d'accès
et liens de mot de passe, messages de groupe, convocations à l'assemblée, confirmations
d'événements, avis sur les notes de frais et circulaires. Chaque e-mail est dans la langue du
membre. Les **Paramètres** montrent l'état de la messagerie et proposent *Envoyer un e-mail de test*.
Sans e-mail, tout fonctionne par impression.

Détails : [E-mail](../backend/src/zaeme/modules/mail/README.md)

### Circulaires à une sélection de membres

![Circulaires](screenshots/fr/34-circular.png "Choisir les destinataires par statut, catégorie et groupe, voir qui n'a pas d'adresse, et envoyer.")

1. Sur **Membres**, cliquez sur **E-mail à cette sélection**.
2. Choisissez le statut, la catégorie et, avec Groupes, un groupe. Zäme montre qui reçoit l'e-mail,
   qui n'a pas d'adresse (envoyez-lui une lettre) et qui s'est désabonné.
3. Écrivez l'objet et le texte, et envoyez.

Les membres se désabonnent avec *Pas de circulaires par e-mail* sous *Mes données* ; chaque
circulaire indique comment.

## Demande d'adhésion en ligne

![Formulaire d'adhésion](screenshots/fr/22-apply.png "Le formulaire public d'adhésion, avec les liens vers les statuts et la déclaration de protection des données.")

Avec le module **Inscription en ligne**, chacun·e peut demander l'adhésion sur un formulaire public
(les paramètres indiquent son adresse pour votre site web). Le spam est tenu à l'écart sans service
externe.

1. La demande apparaît comme un membre au statut *Adhésion demandée*.
2. Sur sa page, le comité l'**accepte** avec la date d'entrée ; la caisse peut facturer la cotisation
   en même temps.
3. Ou la **refuse** : la fiche est supprimée, puisque la personne n'est jamais devenue membre.

![Demande ouverte](screenshots/fr/23-application.png "Le comité accepte une demande, au choix avec la facture de cotisation, ou la refuse.")

Détails : [Inscription en ligne](../backend/src/zaeme/modules/applications/README.md)

## Groupes et dates

![Groupes](screenshots/fr/24-groups.png "Les groupes créés à la main et les groupes automatiques pour tous les membres, le comité et chaque catégorie.")

Avec le module **Groupes & rendez-vous**, les groupes de travail et les commissions ont leur propre
espace. Le comité crée un groupe et choisit ses **responsables** ; les responsables écrivent au
groupe, planifient les séances et choisissent les membres. Les **groupes automatiques** (tous les
membres, le comité, chaque catégorie) se forment d'eux-mêmes ; seul le comité leur écrit.

![Un groupe](screenshots/fr/25-group.png "Un groupe vu par sa responsable : écrire un message, planifier une séance ou un sondage de dates.")

* Les **messages** restent dans Zäme, aussi pour les membres qui arrivent plus tard ; avec l'e-mail
  activé, ils partent aussi dans les boîtes du groupe.
* **Séances** : les membres répondent *oui*, *non* ou *peut-être*. Tout le groupe voit les réponses
  et les remarques. Imprimez la liste de présence ; ajoutez la séance à un calendrier. Une séance
  peut se répéter (chaque semaine, chaque mois …).
* **Sondages de dates** : les membres cochent les dates qui leur conviennent ; la responsable fixe la
  meilleure et le groupe est convoqué.

![Une séance](screenshots/fr/26-meeting.png "Une séance vue par un membre : détails, ma réponse, les réponses de tous.")

![Sondage de dates](screenshots/fr/27-poll.png "Chaque membre coche les dates qui lui conviennent ; la responsable fixe la date.")

**Dates** liste les prochaines séances de tous vos groupes. Vous y créez un **abonnement au
calendrier** personnel pour votre téléphone ou Outlook. Il n'est affiché qu'une fois : traitez-le
comme un mot de passe.

![Dates](screenshots/fr/28-dates.png "Les prochaines séances de tous mes groupes et l'abonnement au calendrier personnel.")

Détails : [Groupes & rendez-vous](../backend/src/zaeme/modules/groups/README.md)

## Événements

![Événements](screenshots/fr/40-events.png "Les prochains événements avec les places libres, et le formulaire pour un nouvel événement.")

Avec le module **Événements** (nécessite Groupes), le comité ou les responsables d'un groupe
annoncent des événements : un concert, un cours, la fête d'été.

1. Créez l'événement sous **Événements** : date, lieu, description, nombre de places, au choix une
   liste d'attente et un délai d'inscription.
2. Les membres s'inscrivent une fois connectés. Pour un événement **public**, partagez le lien
   d'inscription : les invité·e·s s'inscrivent sans accès.
3. L'organisateur·trice voit la liste et l'exporte en CSV.

![Un événement](screenshots/fr/41-event.png "Les inscriptions avec export CSV, le lien d'inscription public, l'annulation de l'événement.")

![Inscription publique](screenshots/fr/42-signup.png "Les invité·e·s s'inscrivent sans accès et acceptent la déclaration de protection des données.")

Quand quelqu'un se désinscrit, la liste d'attente avance. Les inscriptions des invité·e·s sont
supprimées quelques jours après l'événement (30 par défaut), comme le veut la protection des
données.

Détails : [Événements](../backend/src/zaeme/modules/events/README.md)

## Carnets d'adresses

![Carnets d'adresses](screenshots/fr/43-address-books.png "Un carnet d'adresses par groupe à télécharger, et qui peut voir vos propres coordonnées.")

Avec le module **Carnets d'adresses** (nécessite Groupes), chaque groupe a un carnet d'adresses
(vCard) à ouvrir sur le téléphone ou dans la messagerie.

* Le comité voit tous les membres. Les autres ne voient que les membres qui ont choisi de partager.
* Chaque membre décide sur la page *Carnets d'adresses* qui voit ses coordonnées (*le comité
  seulement*, *mes groupes* ou *tous les membres*) et lesquelles (e-mail, téléphone, adresse).
* Au choix, un·e administrateur·trice connecte un **serveur CalDAV/CardDAV** (Nextcloud,
  Radicale …) sous *Administration → Calendriers et carnets d'adresses* : les téléphones reçoivent
  alors de là les carnets d'adresses et calendriers des groupes. Utilisez un mot de passe
  d'application. Zäme écrit dans un seul sens : corrigez dans Zäme.

![Calendriers et carnets d'adresses](screenshots/fr/44-dav.png "La connexion à un serveur CalDAV/CardDAV ; le mot de passe est enregistré chiffré.")

Détails : [Carnets d'adresses](../backend/src/zaeme/modules/addressbooks/README.md)

## Assemblée générale

![Assemblée générale](screenshots/fr/35-assembly.png "Ordre du jour, présence, votes et élections, et le procès-verbal.")

L'assemblée générale est l'organe suprême de l'association (art. 64 CC). Avec le module
**Assemblée générale**, le comité la prépare sous **Association → AG** :

1. **Planifier** : date, lieu et ordre du jour (information, vote, élection). Une nouvelle assemblée
   peut partir de l'ordre du jour habituel.
2. **Convoquer** : vérifiez la lettre type, puis convoquez chaque membre, par e-mail ou par lettre.
   Zäme refuse une convocation hors du délai (20 jours sauf autre réglage dans les paramètres).
3. **Réponses** : les membres répondent *Je viens* ou *Excusé·e*.
4. **Le jour même** : imprimez la liste de présence à signer, cochez qui est présent.
5. **Décisions** : saisissez oui, non et abstentions ; Zäme montre le résultat selon la règle de
   majorité (par défaut la majorité des membres présents, art. 67 CC). Seuls les objets annoncés
   dans la convocation peuvent être décidés.
6. **Procès-verbal** : Zäme le rédige avec la présence et les décisions ; complétez la discussion et
   approuvez-le. L'assemblée est alors close.

Les membres voient les convocations, l'ordre du jour, les décisions et les procès-verbaux approuvés.

Détails : [Assemblée générale](../backend/src/zaeme/modules/assembly/README.md)

## Notes de frais

![Notes de frais](screenshots/fr/36-expenses.png "Les notes soumises et approuvées, prêtes pour le fichier de paiement pain.001.")

Avec le module **Frais**, les membres sont remboursés sans papier.

**Membre :** sous **Frais**, saisissez date, montant, motif et une photo de la quittance. Indiquez
une fois votre IBAN sous *Mes données*. Vous pouvez retirer une note tant qu'elle n'est pas décidée.

**Caisse** (*Comptabilité → Frais* ; l'aperçu montre les nouvelles notes) :

1. **Approuver** avec le compte de charges (et le projet), ou **refuser** avec un motif.
2. Téléchargez le **fichier de paiement** (pain.001) avec toutes les notes approuvées et
   téléversez-le dans l'e-banking. Zäme ne paie rien lui-même.
3. Comptabilisez les paiements : importez le relevé bancaire, ou cochez les notes et
   comptabilisez-les à la main.

Les notes qu'un·e caissier·ère approuve ou paie pour soi-même sont signalées aux
vérificateur·trice·s des comptes.

Détails : [Frais](../backend/src/zaeme/modules/expenses/README.md)

### Décompter du travail, personnes externes

* En plus des frais, un membre peut décompter du **travail** : heures × tarif, ou un montant. Sans
  facture propre, Zäme établit un rapport de travail comme pièce. Une personne qui n'est pas
  indépendante touche un salaire : la caisse voit une remarque, et au-delà de CHF 2'500 par an cela
  relève des [salaires](#engagements-et-salaires).
* Les **personnes externes** (non membres, payées par l'association) sont saisies avec le statut
  *Externe (non membre)* et reçoivent un accès pour décompter frais et travail. Elles ne reçoivent
  ni facture de cotisation, ni convocation à l'assemblée, ni circulaires.

## Dons

![Dons](screenshots/fr/37-donations.png "Totaux annuels par donateur·trice, formulaire d'écriture et attestations de dons en PDF.")

Avec le module **Dons**, *Comptabilité → Dons* montre les dons d'une année par donateur·trice.

1. **Comptabiliser un don** : donateur·trice (un membre ou une personne externe), date, montant,
   compte.
2. En fin d'année, **Établir les attestations** : chaque donateur·trice reçoit une attestation
   numérotée avec les dons de l'année et le texte d'exonération fiscale des paramètres (sans ce
   texte, c'est une lettre de remerciement). Un montant minimum écarte les petits dons.
3. Imprimez-les toutes dans un seul PDF, trié par NPA.

Si un don change après l'émission, l'attestation est marquée *dépassée* : établissez-la à nouveau.
Les membres trouvent leurs propres attestations sous *Mes données*.

Détails : [Dons](../backend/src/zaeme/modules/donations/README.md)

### Soutiens

Sous *Dons → Soutiens*, la caisse définit des niveaux (par exemple : au moins CHF 100 en 12 mois).
Zäme calcule le niveau de chaque donateur·trice à partir des dons et jusqu'à quand il vaut. D'autres
systèmes peuvent lire la liste avec un [jeton API](#jetons-api).

## TWINT

Avec le module **TWINT**, l'association montre ses codes TWINT là où l'on paie et comptabilise les
versements. Zäme ne crée pas de codes TWINT : obtenez-les gratuitement dans le portail TWINT, de
préférence un par usage.

1. Saisissez le code sous *Comptabilité → TWINT* : nom, lien de paiement ou image, compte de
   produits, au choix un groupe, un événement ou un projet. Les responsables de groupe et les
   organisateur·trice·s d'événements ajoutent les leurs.
2. Imprimez l'affiche (*À imprimer (PDF)*) pour le stand.
3. Quand TWINT verse, saisissez par code le montant brut et la commission du relevé TWINT, avec le
   relevé comme pièce. L'import bancaire attribue ensuite le crédit de TWINT.

Détails : [TWINT](../backend/src/zaeme/modules/twint/README.md)

## Engagements et salaires

![Engagements et salaires](screenshots/fr/45-employment.png "Les engagements, les brouillons et versements en cours, et les délais.")

Beaucoup d'associations paient un peu quelques personnes : la direction musicale, un·e
entraîneur·euse, la personne qui nettoie. Le module **Engagements et salaires** (*Finances →
Salaires*) traite leurs salaires avec les règles suisses qui se trompent le plus souvent dans un
tableur : AVS/AI/APG, AC, assurance-accidents, salaires de minime importance jusqu'à CHF 2'500 par
an, associations culturelles.

1. **Paramètres et taux** : type d'association, caisse de compensation, assureur accidents, les
   taux qu'ils fixent.
2. **Ajouter un engagement** pour un membre ou une personne externe : salaire au mois, à l'heure, à
   l'intervention ou à l'année, numéro AVS, IBAN.
3. Saisissez les **heures et interventions** au fur et à mesure.
4. **Décompte** : choisissez le mois ; Zäme établit un brouillon de décompte par engagement avec son
   calcul et ses avertissements. Vérifiez, puis comptabilisez.
5. **Versement** : téléchargez le fichier pain.001 pour l'e-banking ; l'import bancaire comptabilise
   les versements.
6. **L'année** : la déclaration des salaires AVS (jusqu'au 30 janvier) et les chiffres du certificat
   de salaire.

![Un décompte de salaire](screenshots/fr/46-payslip.png "Salaire brut, déductions, salaire net et cotisations de l'association.")

![L'année salariale](screenshots/fr/47-employment-year.png "Les chiffres par personne pour la déclaration des salaires et les certificats de salaire.")

Un décompte comptabilisé n'est jamais modifié : corrigez-le avec *Corriger*. Les employé·e·s avec un
accès voient leurs décomptes sous *Mes données*. Au-delà de quelques employé·e·s, un programme de
salaires ou une fiduciaire est le meilleur choix.

Détails : [Engagements et salaires](../backend/src/zaeme/modules/employment/README.md)

## Documents

![Documents](screenshots/fr/39-documents.png "Statuts, règlements et procès-verbaux avec leurs versions, pour le comité ou pour tous les membres.")

Avec le module **Documents**, les statuts, règlements, procès-verbaux et rapports annuels sont au
même endroit.

1. **Téléversez** un document avec titre, type, date et visibilité : *comité seulement* ou *tous les
   membres*.
2. Pour une version révisée, *Téléverser une nouvelle version* : les anciennes restent.
3. **Archivez** un document qui ne vaut plus, au lieu de le supprimer.

Sous *Paramètres → Statuts & droit*, le lien vers les statuts peut pointer sur les statuts en
vigueur ; le formulaire d'adhésion les lie aussi. Avec le module Assemblée générale, les
convocations et procès-verbaux sont listés ici également.

Détails : [Documents](../backend/src/zaeme/modules/documents/README.md)

## Jetons API

![Jetons API](screenshots/fr/48-tokens.png "Accès en lecture seule pour un autre programme, limité aux domaines choisis et à une date d'expiration.")

Avec le module **Jetons API**, un autre programme (un tableur, un script, le site web) peut lire la
liste des membres ou la comptabilité sans mot de passe.

1. Sous **Administration → Jetons API**, indiquez un nom, ce qu'il peut lire et une date
   d'expiration.
2. Copiez le jeton : il n'est affiché qu'une fois.
3. *Retirer* y met fin à tout moment ; la liste montre sa dernière utilisation.

Un jeton ne fait que lire, et jamais plus que votre propre accès. Il prend fin quand votre mot de
passe change.

Détails : [Jetons API](../backend/src/zaeme/modules/tokens/README.md)

## Comptes annuels et clôture

![Comptes annuels](screenshots/fr/13-annual-accounts.png "Compte de résultat et bilan avec les chiffres de l'exercice précédent et les lignes de signature.")

**Comptes annuels** montre le compte de résultat et le bilan de n'importe quel exercice avec
l'exercice précédent, le résultat par [projet](#projets-centres-de-couts) et les lignes de signature.
**Imprimer / PDF** pour les vérificateur·trice·s des comptes et l'assemblée générale. Un exercice en
cours est marqué *provisoire*.

![Clôture annuelle](screenshots/fr/14-year-close.png "La clôture annuelle vérifie la comptabilité avant de verrouiller la période.")

**Clôture annuelle**, une année à la fois, la plus ancienne d'abord :

1. Zäme vérifie que la comptabilité est correcte, que l'année est terminée et que le bilan est
   équilibré.
2. Confirmez en tapant l'année.
3. L'année est verrouillée : les corrections vont dans l'année suivante, et un tag git marque la
   comptabilité clôturée pour que toute modification soit détectable (Olico).

Aucune écriture de clôture n'est nécessaire : le résultat est reporté de lui-même. Quand vous
commencez avec Zäme, comptabilisez une fois les soldes d'ouverture avec une *Écriture de transfert*.

Détails : [Core](../backend/src/zaeme/core/README.md)

### Budget

![Budget](screenshots/fr/29-budget.png "Produits et charges prévus par compte, à côté du budget et du réel de l'année précédente.")

Avec le module **Budget**, *Comptabilité → Budget* tient un montant par compte de produits et de
charges pour un exercice, aussi le prochain.

1. *Reprendre le budget de l'année précédente* comme point de départ, ou tapez les montants.
2. Enregistrez.

Les comptes annuels montrent alors les colonnes *Budget* et *Écart*.

Détails : [Budget](../backend/src/zaeme/modules/budget/README.md)

## Modules

![Modules](screenshots/fr/31-modules.png "Activer et désactiver les modules optionnels ; désactiver ne supprime aucune donnée.")

Les membres et la comptabilité sont toujours là. Un·e administrateur·trice active les autres modules
sous **Administration → Modules** : une petite association ne voit que ce qu'elle utilise.
L'[aperçu](#apercu) les liste.

* **Désactiver ne supprime rien** : les données reviennent quand vous réactivez le module, et ses
  écritures restent dans la comptabilité. L'export des données d'un membre contient toujours tout.
* Un module qui en nécessite un autre (Rappels et Ménages nécessitent Cotisations des membres ;
  Événements et Carnets d'adresses nécessitent Groupes) est activé avec lui.
* La page **Aide** a une carte pour chaque module activé. *Aide → À propos de Zäme* montre la version
  et le code source.

### Extensions

Une association peut avoir un module écrit rien que pour elle, comme **extension**. La personne qui
exploite Zäme l'installe ; elle apparaît alors sur la page *Modules*, marquée *Extension*, et reste
désactivée jusqu'à ce que vous l'activiez. Une extension voit toutes les données : ne l'activez que
si vous faites confiance à sa source. Pour les développeur·euse·s :
[MODULES-AUTHORS.md](MODULES-AUTHORS.md).

## Paramètres

![Paramètres](screenshots/fr/16-settings.png "Coordonnées de l'association, IBAN pour les QR-factures, options statutaires et catégories de membres avec leurs cotisations.")

Les administrateur·trice·s modifient les paramètres sous **Administration → Paramètres** :

* nom, adresse, e-mail et **IBAN** de l'association (nécessaire pour les QR-factures) ;
* langue par défaut, début de l'exercice, préavis de démission, délai de conservation ;
* **catégories de membres** et leurs cotisations ;
* champs supplémentaires pour les membres, fenêtre d'enveloppe, liens vers les statuts et la
  déclaration de protection des données ;
* les paramètres des modules activés (niveaux de rappel, délai et majorité de l'assemblée, texte de
  l'attestation de dons, état de la messagerie …).

*Accès & rôles*, *Modules*, *Connexion avec OpenID Connect*, *Calendriers et carnets d'adresses* et
*Salaires → Paramètres et taux* ont leurs propres pages.

## Données, sauvegarde et partage

![Données et sauvegarde](screenshots/fr/17-data-backup.png "Sauvegarde en un clic, contrôle d'intégrité, remote git privé et historique des modifications.")

Toutes les données sont un dossier de simples fichiers texte, qui est aussi un dépôt git. **Chaque
modification est un commit** avec son auteur·e et son heure : l'historique est complet et
inaltérable.

Sous **Administration → Données & sauvegarde** (caisse et administration) :

* **Télécharger la sauvegarde complète** : un seul fichier avec tout l'historique. Restaurez-le avec
  `git clone`.
* **Contrôle d'intégrité** : vérifie les données git et la comptabilité. Lancez-le régulièrement
  (Olico).
* **Remote git privé** (saisi par l'administration) : Zäme pousse après chaque enregistrement ;
  poussez et récupérez aussi à la main. Utilisez une clé de déploiement SSH, jamais un mot de passe
  dans l'adresse.
* L'historique des modifications, les années clôturées et toute tâche d'arrière-plan échouée.

La comptabilité s'ouvre dans d'autres outils beancount (Fava) ; les membres et les paramètres sont
des fichiers YAML lisibles dans n'importe quel éditeur.

Certaines choses restent sur le serveur et **ne sont pas dans la sauvegarde** : les configurations
de connexion à deux facteurs, les jetons API, les liens de calendrier, les connexions au serveur de
calendrier et à OpenID Connect. Après une restauration depuis le fichier de sauvegarde,
configurez-les à nouveau ; membres, comptabilité et documents sont complets.

> Les données contiennent des données personnelles. Conservez-les uniquement dans des dépôts
> **privés** et n'en donnez l'accès qu'au comité.
{: .warn }

Détails : [Core](../backend/src/zaeme/core/README.md) et [ARCHITECTURE.md](ARCHITECTURE.md)

### Ce qui tourne en arrière-plan

Un second programme, le **worker**, tourne à côté de l'application (Docker le démarre) : il envoie
les e-mails, archive les PDF comme pièces, pousse vers le remote git, synchronise le serveur de
calendrier et, une fois par heure, fait prendre effet aux démissions et fait le ménage. Une tâche
échouée est relancée et affichée sous *Données & sauvegarde*.

### Ligne de commande (pour la personne qui exploite le serveur)

L'essentiel se fait dans l'application. `zaeme --help` liste les commandes sur le serveur, par
exemple `zaeme init` (une nouvelle association), `zaeme reset-password` (quand le seul
administrateur est bloqué), `zaeme import-members`, `zaeme check` et `zaeme demo`. Voir
[HOSTING.md](HOSTING.md).

## Exploiter Zäme

Chaque association a son propre Zäme : ses propres données, accès et serveur. Rien n'est partagé.

* **Auto-hébergé :** `docker compose up -d` démarre l'application, le serveur et le worker.
* **Avec un service d'hébergement :** le service crée l'association et envoie au premier
  administrateur un lien d'invitation.

Installation, configuration et messagerie : [HOSTING.md](HOSTING.md).

## Le cadre juridique en bref

| Sujet | Règle | Dans Zäme |
|---|---|---|
| Qui tient la comptabilité | Le comité, selon les règles comptables du CO (art. 69a CC) | Rôle Caisse |
| Étendue | Associations non tenues de s'inscrire : recettes, dépenses et patrimoine (art. 957 al. 2 CO) | Formulaires recette/dépense, partie double en dessous |
| Principes | Complète, véridique, chaque écriture justifiée par une pièce, vérifiable (art. 957a CO) | Pièces numérotées, justificatifs, extournes au lieu de suppressions |
| Conservation | Livres et pièces 10 ans (art. 958f CO), inaltérables (Olico) | Historique git, tags de clôture, contrôle d'intégrité |
| Révision | Contrôle formel seulement pour les grandes associations (art. 69b CC), sinon selon les statuts | Rôle de vérification en lecture seule, comptes imprimables |
| Démission | Préavis de 6 mois pour la fin de l'année ; les statuts peuvent le raccourcir (art. 70 CC) | Démission en ligne avec la date |
| Cotisations | Seulement si les statuts les prévoient (art. 71 CC) | Catégories avec cotisations |
| Assemblée générale | Organe suprême ; majorité des membres présents, seuls les objets annoncés (art. 64, 67 CC) | Délai de convocation, règle de majorité, procès-verbal |
| Liste des membres | Les associations inscrites la conservent 5 ans après la sortie (art. 61a CC) | Suppression seulement après le délai de conservation |
| Salaires | Décompte écrit (art. 323b CO), conditions écrites (art. 330b CO), assurances sociales | Décompte de salaire en PDF conservé comme pièce |
| Protection des données | Droit d'accès (art. 25 LPD), minimisation des données | Export en libre-service, uniquement ses propres données, inscriptions des invité·e·s supprimées |

Détails et sources : [RESEARCH.md](RESEARCH.md). Ceci n'est pas un avis juridique ; les statuts et
le droit en vigueur priment.

## Modifier ce document

Ce guide est en Markdown, en anglais (`FEATURES.md`), en allemand (`FEATURES.de.md`) et en français
(`FEATURES.fr.md`). Après modification, reconstruisez le HTML et le PDF :

```
.venv/bin/python docs/build_docs.py --no-shots   # HTML + PDF seulement
.venv/bin/python docs/build_docs.py              # refaire aussi les captures (nécessite Chromium)
```

Les images utilisent leur titre Markdown comme légende : `![alt](screenshots/fr/fichier.png "Légende")`.
Les captures d'écran proviennent d'une démo fraîche dans la langue du guide. Les textes de
l'interface sont dans `frontend/src/locale/`, les messages du serveur dans `backend/src/zaeme/locale/`.
