# Zäme comparé aux autres logiciels associatifs suisses

Une comparaison honnête, côte à côte : comment Zäme se situe face aux outils cloud et bureautiques que les associations suisses utilisent réellement pour leurs membres, leurs cotisations, leurs assemblées générales et leur comptabilité — et ce qu'un logiciel libre en fichiers texte fait différemment.

**État nov. 2026** `10 outils comparés` `19 modules optionnels` `Open source (AGPL-3.0)` `CHF 0 auto-hébergé`
{: .badges }

[English](COMPARISON.md) · [Deutsch](COMPARISON.de.md) · **Français** · [Guide des fonctionnalités](FEATURES.fr.md)
{: .lang }

> Recherche effectuée le 23 novembre 2026 à partir des sites et tarifs publics des éditeurs ainsi que de comparatifs suisses (voir [Sources](#sources)) ; les lignes *Lettres et e-mails dans la langue de chaque membre* et *Calendriers, carnets d'adresses et connexions sur des standards ouverts*, ainsi que les cellules des éditeurs de *Carnets d'adresses pour téléphone et messagerie*, ont été recherchées le 26 novembre 2026. La colonne Zäme reflète l'état au 26 novembre 2026. Les pages des éditeurs sont du marketing : une fonction n'est comptée présente que si l'éditeur l'indique. Les tarifs évoluent souvent — vérifiez-les avant de les citer.
{: .note }

[TOC]

## Produits comparés

Deux catégories d'outils se disputent l'attention du même caissier ou de la même caissière :

* **Logiciels associatifs tout-en-un** : membres, cotisations et comptabilité au même endroit
  (ClubDesk, Webling, DigitalMembers, Fairgate, hitobito, Membear).
* **Logiciels de comptabilité** que les associations combinent avec un tableur pour leurs membres
  (Banana, CashCtrl, bexio).

| Produit | Entreprise, siège | Modèle | Hébergement des données | Langues de l'interface | CHF par an, ~100 membres |
|---|---|---|---|---|---|
| **Zäme** | open source (AGPL-3.0) | appli web (Docker), auto-hébergée ou via hébergeur | où vous l'hébergez | DE, FR, IT, EN (IT pas encore relu par une personne de langue maternelle) | **0** auto-hébergé (plus votre serveur) |
| [ClubDesk](https://www.clubdesk.ch) | reeweb ag, Bâle | cloud | CH (indication éditeur) | DE, FR, IT | 0 jusqu'à 50 membres (limité) · 156 (S, 100) · 240 (M, 250) · 432 (L, 500), TVA incl. |
| [Webling](https://www.webling.ch) | uSystems GmbH, Winterthour | cloud | CH, deux centres de données à Zurich | DE, FR, IT, EN | 0 jusqu'à 50 (sans compta ni e-mail) · 178.80 (100) · 310.80 (250) · 478.80 (500) |
| [DigitalMembers](https://digitalmembers.ch) | Truecode Engineering GmbH, Villigen AG | cloud + appli native | Allemagne (Hetzner) | DE, FR, IT, EN | 99 (30) · 149 (100) · 269 (300) · 419 (500), hors TVA |
| [Fairgate](https://www.fairgate.ch) | Fairgate AG, Dübendorf | cloud, modulaire | non indiqué | DE, FR, IT, EN | contacts gratuits jusqu'à 100 ; module finances sur devis (≈ 450 pour 150 membres, estimation tierce) |
| [hitobito](https://hitobito.com) | Hitobito AG, Berne | open source, auto-hébergé ou cloud | CH (offre cloud) | multilingue (utilisé en 3 langues par des fédérations) | 0 auto-hébergé · 1 320 cloud (CHF 110/mois, hors TVA), sans limite de membres |
| [Membear](https://www.membear.ch) | siebenberge gmbh, CH | cloud | non indiqué | DE, EN (site) | 0 (sans limite) · 90 avec comptabilité · 290 « Autopilot », TVA incl. |
| [Banana Comptabilité](https://www.banana.ch) | Banana.ch SA, Tessin | logiciel de bureau | votre ordinateur | 8 langues | 0 (max. 70 écritures) · 89 (Professional) · 179 (Advanced) |
| [CashCtrl](https://cashctrl.com) | CashCtrl AG, Münchenstein | cloud | CH | DE, EN (PDF aussi FR, IT) | 0 (1 utilisateur) · tarif PRO non publié ; rabais OBNL sur demande |
| [bexio](https://www.bexio.com/fr-CH/logiciel-pour-associations) | bexio AG | cloud + appli | CH (ISO 27001) | DE, FR, IT, EN | 420 (Basic, 1 utilisateur, hors TVA) ; bon de 50 % la 1re année pour associations jusqu'au 31.12.2026 |

La liste de Swiss Olympic (juillet 2024) mentionne également GestiClub, Insieme (Curion),
Localclubs, Q3 Vereinssoftware, VereinWeb, VVV ainsi que, pour la communication d'équipe uniquement,
BeUnity, Klubraum et Unite. SportMember, Vereinsplaner, easyVerein et Campai sont des produits
allemands, danois ou autrichiens aussi vendus en Suisse. Ils ne figurent pas dans les tableaux
ci-dessous car ils sont moins répandus ici ou ne couvrent pas la comptabilité suisse.

## Matrice des fonctionnalités

✓ oui · ◐ partiellement ou dans un forfait supérieur · – non · ? l'éditeur ne le précise pas
{: .legend }

### Membres et libre-service

| Fonctionnalité | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Registre des membres avec catégories et statuts | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ | ◐ |
| Champs personnalisés pour les membres | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | – | ✓ | ◐ |
| Ménages / cotisations famille | ✓ (une facture par ménage, cotisation par ménage ou par membre) | ? | ? | ✓ | ✓ | ? | ? | – | – | – |
| Groupes, équipes, hiérarchie de fédération | ◐ (groupes de travail avec responsables, groupes automatiques par catégorie ; pas de hiérarchie fédérative) | ✓ | ✓ | ✓ | ✓ | ✓ | ? | – | – | – |
| Accès individuel pour chaque membre | ✓ | ◐ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Les membres mettent à jour leurs propres données | ✓ | ✓ | ✓ | ✓ (validation comité) | ✓ | ✓ | ✓ | – | – | – |
| Les membres voient et paient leurs factures | ✓ (avec originaux archivés ; les membres d'un ménage voient la facture du ménage en lecture seule ; avec les modules, aussi leurs attestations de dons, décomptes de salaire et prêts) | ? | ? | ✓ | ? | ? | ✓ | – | – | – |
| Formulaire d'adhésion en ligne | ✓ (anti-spam sans service tiers ; consentement aux statuts et à la protection des données enregistré ; acceptation avec la première facture de cotisation) | ✓ | ✓ | ✓ | ✓ | ? | ✓ (avec paiement) | – | – | – |
| Démission en ligne avec délai légal (art. 70 CC) | **✓** | – | – | ◐ (formulaire, sans calcul du délai) | – | – | – | – | – | – |
| Conservation des anciens membres (art. 61a CC) | **✓** | – | – | ? | – | – | – | – | – | – |
| Export des données en libre-service (art. 25 LPD) | **✓** (JSON avec tout ce que chaque module conserve, aussi des modules désactivés) | – | – | ? | – | – | – | – | – | – |
| Historique des modifications par membre (qui, quand, quoi) | ✓ | ? | ◐ (modifications récentes) | ? | ? | ? | ? | – | – | – |
| Application mobile native | – (application web adaptée aux téléphones) | – | – | ✓ | – | – | – | – | – | ✓ (pour utilisateurs) |
| Carte de membre numérique | – | – | – | ✓ | ◐ | ? | – | – | – | – |
| Import / export CSV | ◐ / ✓ (import uniquement en ligne de commande sur le serveur, `zaeme import-members`, tout ou rien ; pas d'import dans l'application web) | ✓ / ✓ | ✓ / ✓ | ? / ✓ | ? / ✓ | ? / ✓ | ? / ✓ | ◐ | ✓ / ✓ | ? / ✓ |

### Comptabilité

| Fonctionnalité | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Comptabilité en partie double | ✓ | ✓ | ✓ | ✓ | ? | – | ◐ | ✓ | ✓ | ? |
| Saisie simple recettes/dépenses pour bénévoles | ✓ | ✓ | ✓ | ? | ✓ | – | ✓ | ✓ | – | ? |
| Plan comptable PME suisse | ✓ | ◐ | ✓ | ? | ✓ (plan propre) | – | ? | ◐ | ✓ (plan propre) | ? |
| Pièce justificative jointe à chaque écriture | ✓ (photos réduites et sans données de localisation ; factures, rappels, attestations de dons et décomptes de salaire émis également) | ? | ✓ | ✓ (lecture IA) | ? | – | ✓ (photo/IA) | ✓ | ◐ | ◐ |
| Écritures inaltérables, correction par extourne uniquement | **✓** | ? | ◐ (modifications archivées) | ? | ✓ (extourne) | – | ? | – | ? | ? |
| Clôture annuelle verrouillant la période | ✓ | ? | ✓ | ? | ? | – | ? | ◐ | ✓ | ? |
| Historique infalsifiable (Olico) | **✓** (git, tags de clôture `abschluss-<année>`, contrôle d'intégrité `git fsck` + livres) | ? | ◐ | ? | ? | – | ? | – | ? | ◐ (archives, Optima) |
| Bilan + compte de résultat avec exercice précédent | ✓ | ✓ | ✓ | ✓ | ✓ | – | ✓ | ✓ | ✓ | ✓ |
| Budget et comparaison budget / effectif | ✓ (module) | ✓ | ✓ | ✓ | ? | – | ◐ | ✓ | ? | ? |
| Centres de coûts / projets | ✓ (tags beancount ; résultat par projet dans les comptes annuels et en CSV ; aussi à l'import bancaire, pour les notes de frais, les dons et les engagements) | ✓ | ✓ | ? | ✓ | – | ? | ✓ | ✓ | ◐ |
| TVA | – | ◐ | ✓ | ? | ✓ | ◐ (taux par article) | ◐ | ✓ | ✓ | ✓ |
| Plusieurs comptabilités (mandants) | – | ◐ | ✓ | ? | ? | – | ? | ✓ | ◐ | ? |
| Accès lecture seule pour vérificateur·trice·s des comptes | ✓ | ? | ✓ | ? | ? | – | ✓ | ◐ (dossier PDF) | ◐ | ◐ |
| Format de fichier ouvert, utilisable avec d'autres outils | **✓** (beancount, YAML) | – | – | – | – | – | – | ◐ (format propre) | – | – |

### Cotisations, factures et paiements

| Fonctionnalité | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| QR-facture suisse | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| QR-IBAN avec référence QR et IBAN avec référence RF | ✓ | ? | ◐ (QR-IBAN) | ? | ? | ? | ? | ? | ✓ | ? |
| Facturation annuelle des cotisations par catégorie | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ◐ | ◐ (récurrentes) | ? |
| Paiements partiels | ✓ | ? | ✓ | ? | ✓ | ? | ? | ? | ? | ? |
| Rappels | ✓ (niveaux avec frais, comptabilisés sur la facture) | ✓ | ✓ | ✓ (automatiques) | ✓ (avec frais) | ? | ✓ | ◐ | ✓ | ? |
| Import de fichiers bancaires (camt.053/054) | ✓ (aussi camt.052 intrajournalier ; crédits groupés répartis par paiement ; une ligne n'est comptabilisée qu'une fois même si des exports se chevauchent ; le fichier est conservé comme pièce) | ◐ | ✓ | ✓ (format ?) | ✓ | – | ◐ | ✓ | ◐ | ◐ (lien e-banking) |
| Rapprochement automatique des paiements aux factures | ✓ (référence QR/RF, numéro de facture dans le texte, ou montant et nom ; avec les modules activés, aussi les paiements des notes de frais et des décomptes de salaire) | ✓ | ✓ | ✓ | ✓ | ? | ✓ | ◐ (règles) | ✓ | ◐ |
| Envoi des factures par e-mail | ✓ (optionnel, SMTP, avec nouvelles tentatives) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ? | ✓ | ✓ |
| Impression groupée pour les membres sans e-mail | ✓ (un PDF trié par NPA) | ✓ | ✓ | ✓ (Poste courrier A) | ✓ | ? | ? | ? | ? | ? |
| Lettres et e-mails dans la langue de chaque membre | ✓ (DE, FR, IT, EN au choix par membre : factures, section paiement QR, rappels, convocations à l'AG, attestations de dons, décomptes de salaire, e-mails) | ? | ◐ (langue de la section paiement QR au choix) | ? | ◐ (langue de correspondance par contact, un modèle par langue) | ◐ (factures, rappels et e-mails d'accès) | ? | ◐ (textes des factures) | ◐ (contacts multilingues ; PDF aussi FR, IT) | ✓ (documents de vente, rappels, décomptes de salaire ; termes traduits par l'utilisateur) |
| TWINT / paiement par carte | – | ◐ | ✓ (RaiseNow) | ✓ | ✓ | – | ✓ | – | – | ◐ (bexio Pay) |
| eBill / recouvrement direct (LSV) | – | ? | – | – | ✓ / ✓ | ◐ (EBICS) | – | – | – | – |
| Dons et attestations de dons | ✓ (par donateur·trice, membres et externes ; attestation PDF annuelle avec exonération fiscale, établie avec un numéro et archivée comme pièce, établie à nouveau après une correction, impression groupée) | ✓ | ◐ | ✓ | ✓ | ◐ | – | ✓ | – | – |
| Notes de frais et fichier de paiement (pain.001) | ✓ (module : photo de la quittance, décomptes de travail heures × tarif avec remarque AVS, logins pour personnes externes, approbation comptabilisée en dette envers le membre, paiement pain.001, l'import bancaire comptabilise les paiements, auto-approbation signalée aux vérificateur·trice·s des comptes) | – | – | ✓ | – | – | ◐ (créanciers) | – | – | ◐ |
| TWINT (codes par groupe et événement, versements comptabilisés avec commissions) | ◐ (module : codes du portail TWINT sur la page du groupe, de l'événement et de l'inscription publique et comme affiche ; le versement est saisi par code avec commission et projet depuis le décompte de TWINT, l'import bancaire comptabilise le crédit sur le compte de transit ; pas d'import automatique d'un prestataire de paiement) | ✓ (offre TWINT pour les associations) | ✓ (offre TWINT pour les associations) | ? | ✓ (offre TWINT pour les associations) | ? | ? | ? | ? | ? |
| Salaires pour quelques employé·e·s (AVS/AC/LAA, salaires de minime importance, décomptes, déclaration des salaires, données du certificat de salaire) | ◐ (module : décomptes de salaire avec AVS/AI/APG, AC, LAA, AF et les règles des salaires de minime importance et du domaine culturel, paiement pain.001 avec rapprochement bancaire, déclaration des salaires AVS en PDF/CSV, données du certificat de salaire ; pas d'ELM/Swissdec, pas de barèmes cantonaux d'impôt à la source, pas de calcul LPP) | ? | ? | ? | ? | ? | ? | ? | ? | ? |

### Communication, événements, documents

| Fonctionnalité | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| E-mails groupés à une sélection de membres | ✓ (circulaires filtrées par statut, catégorie et groupe, avec désabonnement ; plus groupes de travail et automatiques) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | – |
| Newsletter | – | – | ◐ (Mailchimp) | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| SMS / notifications push / WhatsApp | – | – | ✓ (SMS) | ✓ | ✓ (SMS) | – | – | – | – | – |
| Carnets d'adresses pour téléphone et messagerie | ✓ (vCard par groupe, module, ou sur tout serveur CardDAV avec les calendriers des groupes via CalDAV ; chaque membre choisit qui voit ses coordonnées) | ? | ◐ (serveur CardDAV propre, pas avec la 2FA) | ✓ (CardDAV) | ? | ◐ (export vCard) | ? | – | ◐ (export vCard) | ? |
| Publipostage et étiquettes | – | ✓ | ✓ | ✓ | ✓ | ✓ (étiquettes) | – | ✓ | – | – |
| Calendrier et événements avec inscription | ✓ (module `events` : événements publics avec inscription aussi sans login, places, liste d'attente, liste en CSV, confirmation par e-mail, données des invités supprimées après l'événement ; séances de groupe avec oui/non/peut-être, séries hebdomadaires / mensuelles, sondages de dates, flux iCal, calendriers des groupes sur tout serveur CalDAV) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | – | – | ◐ |
| Listes de présence | ✓ (séances et assemblée générale, PDF avec colonne de signature) | ✓ | ✓ | ? | ? | ? | – | – | – | – |
| Cours et qualifications | – | – | – | ✓ | ✓ | ✓ | – | – | – | – |
| Assemblée générale : convocation, présence, votes, PV | ✓ (ordre du jour, délai, lettre/e-mail, liste de présence à signer, votes et élections, procès-verbal dans git) | ◐ (modèles) | – | ◐ (wiki) | – | – | – | – | – | – |
| Inventaire et prêt (instruments, costumes, matériel) | ✓ (module : numéro de série, valeur, emplacement, prêts aux membres avec historique, les membres voient les leurs) | ? | ? | ? | ? | ? | ? | ? | ? | ? |
| Stockage de documents | ✓ (justificatifs et chaque lettre émise : factures, rappels, attestations de dons, décomptes de salaire ; module : statuts, règlements, PV avec versions, pour le comité ou tous les membres, aussi sous *Mes données* ; les statuts en vigueur liés publiquement et depuis le formulaire d'adhésion ; convocations et PV des AG listés) | ✓ | ✓ | ✓ (Google Drive) | ✓ | ? | – | – | ◐ | ◐ |
| Créateur de site web | – | ✓ | ◐ (plugin WordPress) | – | ✓ | – | – | – | – | – |

### Données, sécurité, ouverture

| Fonctionnalité | Zäme | ClubDesk | Webling | DigitalMembers | Fairgate | hitobito | Membear | Banana | CashCtrl | bexio |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Open source | ✓ (AGPL) | – | – | – | – | ✓ | – | – | – | – |
| Auto-hébergement possible | ✓ (Docker Compose, images épinglées, contrôles de santé, smoke test ; HTTPS automatique ; ou exploité par un service d'hébergement via une interface de provisionnement, une instance par association) | – | – | – | – | ✓ | – | ✓ (bureau) | – | – |
| Sauvegarde complète avec tout l'historique, en un clic | **✓** (git bundle ; plus push/pull vers un dépôt git privé après chaque enregistrement) | ? | ◐ (ZIP annuel) | ✓ (téléchargement complet) | ? | ✓ (auto-hébergé) | ✓ (export) | ✓ (fichier) | ✓ (sauvegardes) | ◐ (export) |
| Piste d'audit complète de chaque modification avec auteur | **✓** | ? | ◐ | ? | ? | ? | ? | – | ? | ? |
| Accès basé sur les rôles | ✓ (5 rôles plus responsables de groupe ; un simple membre ne voit que ses propres données, garanti par l'API) | ✓ | ✓ (par champ) | ✓ | ✓ (25 droits) | ✓ | ? | – | ◐ | ◐ |
| Connexion à deux facteurs | ✓ (TOTP pour chaque accès, proposée sans être imposée, codes de secours, réinitialisation par un·e administrateur·trice) | ? | ✓ | ✓ (+ passkeys) | ? | ? | ? | – | ? | ? |
| Authentification unique (OpenID Connect) | ✓ (module `oidc` : tout fournisseur standard ou les comptes du service d'hébergement, associés aux accès Zäme, back-channel logout) | ? | ? | ? | ? | ? | ? | – | ? | ? |
| Calendriers, carnets d'adresses et connexions sur des standards ouverts (iCal, vCard, CalDAV/CardDAV, OpenID Connect) | ✓ (tout serveur ou fournisseur standard, rien de propre à un produit ; synchronisation à sens unique, Zäme reste la source) | ◐ (abonnement et import iCal) | ◐ (iCal ; serveur CardDAV propre, sans synchronisation vers un autre serveur) | ◐ (CardDAV, connexion OpenID Connect ; calendrier uniquement via Google) | ◐ (téléchargement et import .ics) | ◐ (iCal, export vCard, fournisseur OpenID Connect) | ◐ (flux iCal) | – | ◐ (import/export vCard) | ◐ (OpenID Connect pour d'autres applications) |
| API | ◐ (API JSON typée avec schéma OpenAPI ; jetons API en lecture seule avec domaine et expiration, module ; plus les fichiers) | – | ✓ (REST) | ✓ (REST, webhooks) | ✓ | ? | ◐ (accès IA lecture seule) | – | ✓ | ✓ |
| Modules propres (extensions) | ✓ (19 modules optionnels intégrés, activés et désactivés sans perte de données, plus des extensions : paquets Python avec point d'entrée (routes, tâches, pages, traductions), autorisés par l'exploitant, activés par un·e administrateur·trice) | ? | ? | ? | ? | ✓ (wagons) | ? | ✓ (extensions) | ? | ? |

## Où se situe Zäme

### Ce que seul Zäme propose (ou fait le mieux)

* **Le droit associatif suisse intégré** — Dates de démission selon l'art. 70 CC, conservation de 5 ans des anciens membres (art. 61a CC), délais de convocation et majorités d'assemblée générale (art. 67 CC), export des données en libre-service (art. 25 LPD), inscriptions des invités aux événements supprimées après l'événement (LPD), chaque membre décidant qui voit ses coordonnées et, pour le personnel rémunéré, le décompte de salaire écrit (art. 323b CO) et les conditions de travail par écrit (art. 330b CO). Aucun autre produit comparé ne réunit ces garanties.
* **Une comptabilité digne de confiance pour la révision** — Écritures en ajout seul avec extournes, chaque modification est un commit git signé par son auteur, les exercices clôturés sont tagués et `zaeme check` contrôle l'intégrité (art. 3 et 10 Olico).
* **Chaque lettre envoyée conservée comme pièce** — Chaque facture, rappel, attestation de dons et décompte de salaire est archivé une fois en PDF immuable tel qu'émis, lié à son écriture. Chaque convocation à l'assemblée générale est conservée telle qu'envoyée. À côté, un journal d'événements en ajout seul consigne les envois (numéros de membre uniquement, sans corps de message).
* **Aucune dépendance, formats ouverts** — Simples fichiers YAML (lisibles et modifiables à la main, commentaires conservés) et [beancount](https://beancount.github.io/) utilisables avec Fava et `bean-query`, sauvegarde complète `git bundle` en un clic, push/pull vers tout dépôt git privé, licence AGPL-3.0 et déploiement Docker Compose partout en Suisse.
* **Standards ouverts, aucune attache à un éditeur** — Flux iCal, carnets d'adresses vCard, synchronisation à sens unique vers tout serveur CalDAV/CardDAV, connexion via tout fournisseur OpenID Connect, une interface OpenAPI typée et des extensions sous forme de simples paquets Python. Rien n'est lié à un seul produit.
* **Gratuit quelle que soit la taille** — Aucune limite de membres, aucun palier payant et aucune tarification par membre (contre CHF 150–500/an pour les offres cloud habituelles).
* **Les détails suisses soignés** — Lettres PDF calibrées pour enveloppes à fenêtre suisses (droite ou gauche) en DE/FR/IT/EN avec section paiement QR, impression groupée triée par NPA, frais de rappel sur la même référence QR, lettres dans la langue de chaque membre, paiements `pain.001` des notes de frais et des salaires, attestations de dons exonérés, ainsi que la déclaration des salaires AVS et les données du certificat de salaire avec les règles des salaires de minime importance et des associations culturelles. L'import camt.052/053/054 reconnaît les paiements de factures et aussi ceux des notes de frais et des décomptes de salaire.
{: .highlights }

### Ce que Zäme couvre

Outre les membres et la comptabilité, Zäme couvre :

* **Finances & cotisations** : import bancaire camt.052/053/054, lettres PDF pour enveloppes à fenêtre et impression groupée, rappels avec frais, budget annuel avec écarts, projets / centres de coûts, notes de frais avec fichier de paiement ISO 20022 `pain.001`, dons avec attestations PDF annuelles et une petite gestion des salaires pour les quelques personnes qu'une association rémunère.
* **Membres, communication & gouvernance** : envoi SMTP optionnel et circulaires filtrées avec désabonnement, adhésion en ligne protégée contre le spam, ménages avec factures groupées de famille, champs personnalisés, connexion à deux facteurs (TOTP) et réinitialisation de mot de passe, groupes de travail avec séances, séries de séances, sondages de dates, flux iCal ainsi que calendriers et carnets d'adresses sur tout serveur CalDAV/CardDAV, événements publics avec inscription des non-membres (places, liste d'attente, données des invités supprimées après l'événement), module d'assemblée générale (ordre du jour, délai, présence, votes et PV dans git), un inventaire avec prêt aux membres, les documents de l'association avec versions, l'interface, les lettres et les e-mails en italien, l'authentification unique avec OpenID Connect (tout fournisseur standard ou le service d'hébergement, back-channel logout), des jetons API en lecture seule avec domaine et expiration, les 19 modules optionnels activés et désactivés sans perte de données ainsi que des extensions hors de l'arborescence des sources. Un service d'hébergement peut exploiter une instance et fournir le serveur CalDAV/CardDAV et la connexion OpenID Connect.

L'interface web requiert JavaScript (application monopage Solid 2 sur une API JSON typée).

### Non inclus

Face aux grandes suites commerciales, Zäme n'offre pas :

* de décompte de TVA (beancount peut tenir des comptes de TVA ; les cotisations en sont exonérées)
* de paiements en ligne (cartes, TWINT à l'inscription) ; la QR-facture couvre l'encaissement des cotisations, les codes TWINT du portail TWINT sont pris en charge
* d'eBill ni de recouvrement direct (LSV)
* de newsletters marketing ni de SMS, de publipostage ni d'étiquettes
* de cours ni de qualifications, de hiérarchie fédérative, de comptabilités multiples
* d'import des membres dans l'application web (il se fait en ligne de commande)
* d'écriture via l'API, de webhooks
* de salaires au-delà du petit cas (ELM/Swissdec, barèmes cantonaux d'impôt à la source, calcul LPP)
* d'application mobile native

### Laissé à d'autres outils, à dessein

* **Créateur de site web** ou **application mobile native** : ClubDesk et DigitalMembers ont des années
  d'avance, et la plupart des associations ont déjà un site. Une bonne mise en page mobile (que Zäme offre)
  et des liens intégrables comme le formulaire d'adhésion suffisent.
* **Chat et messagerie d'équipe** : Klubraum, BeUnity et Unite sont gratuits et spécialisés pour cela.
* **Comptabilité salariale au-delà de quelques employé·e·s** : ELM/Swissdec, barèmes cantonaux d'impôt à
  la source, plans de prévoyance et indemnités journalières restent chez bexio, KLARA ou une fiduciaire.
  Le module `employment` couvre le petit cas courant (direction, entraînement, nettoyage) et dit quand
  passer à autre chose.

## Sources

Sites des éditeurs consultés le 23 novembre 2026 :

* ClubDesk : [accueil](https://www.clubdesk.ch/fr/page-d-accueil), [tarifs](https://www.clubdesk.ch/fr/prix), [membres](https://www.clubdesk.ch/fr/gestion-des-membres), [factures & comptabilité](https://www.clubdesk.ch/fr/factures-et-comptabilite-d-association), [dons](https://www.clubdesk.ch/de/spendenverwaltung), [calendrier](https://www.clubdesk.ch/fr/calendrier-du-club), [comparaison](https://www.clubdesk.ch/de/vereinssoftware-vergleich)
* Webling : [fonctionnalités](https://www.webling.ch/fr/fonctions), [offres](https://www.webling.ch/fr/offres), [comptabilité](https://www.webling.ch/fr/comptabilite), [factures](https://www.webling.ch/fr/factures), [communication](https://www.webling.ch/fr/communication), [calendrier](https://www.webling.ch/fr/calendrier)
* DigitalMembers : [accueil](https://digitalmembers.ch/fr/), [logiciel associatif](https://digitalmembers.ch/fr/logiciel-pour-associations/), [tarifs](https://digitalmembers.ch/fr/tarifs/)
* Fairgate : [accueil](https://www.fairgate.ch), [offre](https://fairgate.ch/angebot/), [points forts](https://fairgate.ch/highlights/), [finances](https://fairgate.ch/finanzen/), [paiement instantané](https://fairgate.ch/instant-payment/)
* hitobito : [accueil](https://hitobito.com/), [factures & paiements](https://hitobito.com/de/produkt/key-features/rechnungen-und-zahlungen), [tarifs](https://hitobito.com/de/preise), [open source](https://hitobito.com/de/produkt/hitobito/open-source)
* Membear : [accueil](https://www.membear.ch/en), [concurrents](https://www.membear.ch/en/competitors) (estimations de prix de l'éditeur)
* Banana : [accueil](https://www.banana.ch/fr), [associations](https://www.banana.ch/fr/node/11569), [acheter](https://www.banana.ch/fr/buy)
* CashCtrl : [accueil](https://cashctrl.com/fr/), [offres](https://cashctrl.com/de/info/plans), [PRO](https://cashctrl.com/de/info/pro)
* bexio : [logiciel associatif](https://www.bexio.com/fr-CH/logiciel-pour-associations), [offres & tarifs](https://www.bexio.com/fr-CH/offres-tarifs)
* Comparatifs : [vereinsfinanzen.ch – Vereinssoftware Schweiz im Vergleich 2026](https://vereinsfinanzen.ch/software/), [Swiss Olympic – Liste de logiciels associatifs (juillet 2024)](https://academy.swissolympic.ch/asset/download/67fddc2b73faefa6800416b3), [PostFinance – partenaires logiciels associatifs](https://www.postfinance.ch/fr/entreprises/type-entreprise/associations/logiciel-pour-associations.html)
* Zäme : [Guide des fonctionnalités](FEATURES.fr.md), [bases juridiques (DE)](RESEARCH.md)

Consultés le 26 novembre 2026 pour les lignes sur les lettres dans la langue de chaque membre, les standards ouverts et les carnets d'adresses :

* ClubDesk : [calendrier](https://www.clubdesk.ch/de/vereinskalender)
* Webling : [historique des versions](https://support.webling.ch/hc/de/articles/360000083203-Changelog-Was-ist-neu), [FAQ](https://www.webling.ch/faq)
* DigitalMembers : [intégrations](https://digitalmembers.ch/de/integrationen)
* Fairgate : [modèles](https://support.fairgate.ch/de/kb/articles/vorlagen-2), [calendrier](https://support.fairgate.ch/de/kb/articles/kalender)
* hitobito : [historique des versions](https://github.com/hitobito/hitobito/blob/master/CHANGELOG.md)
* Membear : [événements](https://www.membear.ch/de/docs/veranstaltungen/uebersicht)
* Banana : [langue des factures](https://www.banana.ch/doc/en/node/9644), [accueil](https://www.banana.ch/en)
* CashCtrl : [personnes](https://cashctrl.com/de/info/free/people)
* bexio : [gestion des contacts](https://www.bexio.com/en-CH/contact-management), [documentation API](https://docs.bexio.com/)
