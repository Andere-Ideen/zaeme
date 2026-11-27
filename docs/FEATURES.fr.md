# Zäme – Guide des fonctionnalités

Gestion associative moderne et open source conçue pour les associations suisses : membres, libre-service, comptabilité en partie double, QR-factures suisses, assemblées générales, notes de frais, dons et comptes annuels — le tout dans de simples fichiers texte au sein d'un dépôt git privé.

**AGPL-3.0** `DE · FR · IT · EN` `Beancount + git` `19 modules optionnels` `Prêt pour Docker`
{: .badges }

[English](FEATURES.md) · [Deutsch](FEATURES.de.md) · **Français** · [Comparaison](COMPARISON.fr.md)
{: .lang }

[TOC]

## Aperçu

Zäme (« ensemble » en suisse allemand) allège la gestion administrative des comités et caissier·ère·s bénévoles — des formulaires simples en surface, des standards ouverts et le droit suisse des associations en dessous.

* **Conçu pour les bénévoles, fiable pour la révision** — Saisie quotidienne simple des recettes et dépenses, avec en dessous une vraie comptabilité en partie double ([beancount](https://beancount.github.io/)), pièces numérotées, justificatifs joints et extournes au lieu de suppressions.
* **Droit suisse intégré** — Délais légaux de démission (art. 70 CC), conservation de 5 ans des anciens membres (art. 61a CC), convocation et majorités d'assemblée générale (art. 64–68 CC), export personnel des données (art. 25 LPD) et historique git inaltérable (Olico).
* **Le Z en chaîne (*Kette*)** — Le logo est un **Z formé d'une chaîne** de quatre points reliés : chaque modification dans Zäme est un commit git rattaché au précédent, et rien n'est jamais retiré de la chaîne.
* **Modulaire et sans dépendance** — Les membres et la comptabilité sont toujours actifs ; dix-neuf modules optionnels (et vos propres extensions) s'activent selon vos besoins (voir [Modules](#modules)). Auto-hébergé avec Docker, sauvegarde complète en un clic.
{: .highlights }

En un coup d'œil, Zäme couvre l'administration complète d'une association suisse :

| Domaine | Ce que Zäme offre |
|---|---|
| **Membres** | Registre des membres avec catégories, statut, dates d'entrée et de sortie, champs supplémentaires, export CSV, suppression après le délai de conservation |
| **Libre-service** | Chaque membre peut recevoir un accès, tient lui-même son adresse à jour, consulte ses factures, exporte ses données et peut démissionner en ligne |
| **Droits** | Rôles pour le comité, la caisse, la vérification des comptes et l'administration. Un simple accès de membre ne voit et ne modifie **que ses propres données**. Connexion à deux facteurs au choix |
| **Connexion avec OpenID Connect** | Connexion facultative avec le compte d'un service de connexion (Keycloak, Authentik, Nextcloud, Microsoft, Google ou le service d'hébergement), associé à l'accès Zäme ; les rôles et la connexion à deux facteurs restent dans Zäme |
| **Comptabilité** | Saisie simple des recettes et des dépenses, avec en dessous une vraie comptabilité en partie double ([beancount](https://beancount.github.io/)), justificatifs joints aux écritures, extournes au lieu de suppressions |
| **Factures** | Cotisations annuelles en un clic, section paiement **QR-facture** suisse, lettres PDF, suivi des paiements, rappels avec frais |
| **Import bancaire** | Fichiers camt de n'importe quel e-banking suisse : les paiements sont attribués à leurs factures, les versements à leurs notes de frais et décomptes de salaire, le reste est comptabilisé sur le compte que vous choisissez |
| **E-mail** | Factures, rappels, invitations d'accès, messages de groupe, convocations à l'assemblée générale et confirmations d'événements par e-mail, ainsi que des circulaires à une liste de membres filtrée (en option, nécessite un serveur de messagerie) |
| **Demande d'adhésion en ligne** | Un formulaire public sous `/apply` ; le comité accepte ou refuse chaque demande |
| **Groupes** | Groupes de travail avec responsables, messages (conservés et par e-mail), séances avec réponses oui / non / peut-être, sondages de dates, listes de présence et abonnement au calendrier personnel |
| **Assemblée générale** | Ordre du jour, convocation par lettre ou e-mail dans le délai, inscriptions, présence, votes et élections, procès-verbal dans git |
| **Comptes annuels** | Compte de résultat et bilan avec chiffres de l'exercice précédent, prêts à imprimer pour les vérificateurs et l'assemblée générale. La clôture annuelle verrouille la période |
| **Projets** | Centres de coûts (une manifestation, une section, un fonds) choisis lors de la saisie ; produits, charges et résultat par projet dans les comptes annuels et en CSV |
| **Budget** | Budget par exercice et par compte, repris de l'année précédente si vous le souhaitez ; budget et écart dans les comptes annuels |
| **Frais** | Les membres et les personnes externes soumettent leurs frais avec une photo de la quittance et leurs décomptes de travail ; le caissier ou la caissière les approuve, les comptabilise et les rembourse avec un fichier pain.001 pour l'e-banking |
| **Ménages** | Les membres qui vivent ensemble (une famille, un couple) reçoivent une facture de cotisation commune adressée à une personne de contact ; une catégorie famille compte une fois par ménage |
| **Dons** | Dons par donateur·trice (membres et donateur·trice·s externes), l'année en un coup d'œil, attestation de dons annuelle en PDF pour les associations exonérées d'impôt, toutes les attestations en une impression |
| **TWINT** | Codes TWINT du portail TWINT par groupe, événement ou usage : code QR sur la page et comme affiche, versements comptabilisés par code avec commission et projet |
| **Engagements et salaires** | Pour les associations qui paient quelques personnes (direction musicale, entraîneur·euse, nettoyage) : engagements, heures et interventions, décomptes de salaire avec AVS/AI/APG, AC, assurance-accidents et règles des salaires de minime importance, écritures, versement par fichier pain.001, déclaration des salaires AVS et données du certificat de salaire |
| **Inventaire** | Instruments, costumes et matériel avec numéro de série, valeur et emplacement ; qui a emprunté quoi depuis quand, avec l'historique des prêts précédents |
| **Documents** | Statuts, règlements, procès-verbaux et rapports annuels avec toutes leurs versions, pour le comité seulement ou pour tous les membres ; les paramètres peuvent renvoyer aux statuts en vigueur |
| **Carnets d'adresses** | Un carnet d'adresses par groupe à télécharger (vCard) pour le téléphone et la messagerie, ou sur votre serveur CalDAV/CardDAV avec les calendriers des groupes ; chaque membre décide qui, en plus du comité, voit ses coordonnées |
| **Événements** | Événements publics (concert, cours, fête d'été) avec inscription aussi pour les non-membres, places limitées et liste d'attente, la liste en CSV ; les données des invités sont supprimées après l'événement |
| **Jetons API** | Accès en lecture seule pour d'autres programmes (tableur, script, site web), limité aux droits choisis et à une date d'expiration, révocable à tout moment |
| **Données & sauvegarde** | Chaque modification est un commit git avec auteur et horodatage. Sauvegarde par `git clone` ou téléchargement d'un seul fichier. Partage via n'importe quel remote git privé. Un service d'arrière-plan (worker) envoie, archive et fait le ménage |
| **Exploitation** | Une instance par association : auto-hébergée avec Docker, ou exploitée par un service d'hébergement |

L'interface parle **français, allemand, italien et anglais**. Chaque personne choisit sa langue
avec le sélecteur de la barre de menu (DE · FR · IT · EN) et le navigateur mémorise ce choix. Les
textes italiens n'ont pas encore été relus par une personne de langue maternelle italienne. Sans
choix, Zäme suit la langue du navigateur, puis la langue par défaut de l'association. Les captures
d'écran de ce guide proviennent de l'association de démonstration intégrée (`zaeme demo --lang fr`) ;
tous les noms sont fictifs.

> **Essayez vous-même :** `zaeme demo ~/zaeme-demo --lang fr && zaeme serve ~/zaeme-demo` démarre
> le serveur de la démo ; `npm run dev` dans le dossier `frontend/` sert ensuite l'application sous
> http://localhost:5173. Connectez-vous avec `anna` (administratrice et comité), `beat` (caissier),
> `carla` (vérificatrice des comptes), `dario` ou `erika` (membres ; ils forment un ménage dont la
> facture de cotisation va à dario), mot de passe `demo-passwort-1`.

## Connexion

![Page de connexion](screenshots/fr/01-login.png "Page de connexion. Les membres utilisent leur nom d'utilisateur ou leur adresse e-mail.")

* Les membres se connectent avec leur **nom d'utilisateur ou leur adresse e-mail**.
* Il n'y a pas d'inscription libre. Un·e **administrateur·trice** crée l'accès sur la page du
  membre, dans la carte **Accès** : un nom d'utilisateur (proposé à partir du nom ; 2 à 40
  caractères, uniquement a–z, 0–9, point, trait d'union et tiret bas) et d'éventuels **rôles
  supplémentaires**. Si l'e-mail est configuré et qu'une adresse est connue, cochez *Envoyer
  l'invitation par e-mail* ; sinon, la page affiche **une seule fois** le **lien d'invitation
  personnel**, à transmettre en main propre. Le lien est valable 14 jours et ne sert qu'une fois.
  Tant que le membre n'a pas choisi de mot de passe, l'accès est marqué *Invitation en attente*.
  Pour un accès existant, la même carte propose *Créer un nouveau lien d'invitation/de
  réinitialisation* (par e-mail ou affiché) et *Modifier les rôles*.
* Un mot de passe compte **au moins 10 caractères** et ne doit pas se composer uniquement de
  minuscules : ajoutez un chiffre ou une majuscule.
* **Mot de passe oublié ?** sur la page de connexion envoie un lien unique par e-mail, valable
  deux heures. La page ne révèle pas si un accès existe : la réponse et les étapes qui la suivent
  sont les mêmes pour un accès connu ou inconnu (le lien arrive quelques secondes plus tard). Au
  plus cinq demandes par heure sont envoyées ; les suivantes reçoivent la même réponse, mais rien ne
  part. Un lien que vous avez demandé vous-même n'annule pas une invitation du comité ; dès qu'un
  mot de passe est défini avec l'un des deux, les deux cessent de fonctionner. Sans e-mail, la page
  invite à s'adresser au comité, et un·e administrateur·trice crée un nouveau lien de
  réinitialisation. La page de connexion n'affiche *Mot de passe oublié ?* que là où le lien peut
  être envoyé (e-mail activé et une adresse publique).
* Les liens dans les e-mails (réinitialisation, invitations, circulaires, messages de groupe, notes
  de frais) utilisent toujours l'adresse publique de l'instance `ZAEME_BASE_URL`, jamais celle
  qu'indique une requête ; sans elle, seulement sur l'ordinateur du serveur lui-même (`localhost`),
  sinon la requête est refusée avec l'indication de la définir.
* **Connexion à deux facteurs** (proposée, jamais obligatoire) : sous *Changer le mot de passe*,
  chaque personne peut ajouter un code d'une application d'authentification (Aegis, FreeOTP,
  Google ou Microsoft Authenticator …). La configuration affiche un code QR et huit **codes de
  secours** à usage unique, affichés **une seule fois** : imprimez-les ou enregistrez-les. La page
  indique ensuite combien il en reste ; pour en obtenir de nouveaux, désactivez puis réactivez la
  connexion à deux facteurs. La désactiver demande votre mot de passe et un code actuel (ou un code de secours). Tant qu'elle est activée,
  l'enregistrement de paramètres sensibles demande aussi le code actuel (par exemple *Connexion avec
  OpenID Connect* ou *Calendriers et carnets d'adresses*). Les clés restent sur le serveur, jamais
  dans git ni dans la sauvegarde : après une restauration sur un autre serveur, chacun·e se connecte
  avec le seul mot de passe et configure à nouveau l'application. L'activation et la désactivation
  figurent dans le journal des événements. Si quelqu'un perd téléphone et codes de secours, un·e
  administrateur·trice la réinitialise sous **Administration → Accès** (page *Accès & rôles*,
  *Réinitialiser la 2FA*) ; pas la sienne, qui ne se désactive que comme ci-dessus.
* Après plusieurs tentatives échouées, la connexion est bloquée pendant 15 minutes.
* Une connexion dure environ **8 heures** ; ensuite, Zäme affiche à nouveau la page de connexion
  (l'exploitant peut le modifier avec `ZAEME_SESSION_MAX_AGE`, en secondes).
* Changer de mot de passe, aussi avec un lien d'invitation ou de réinitialisation, déconnecte toutes
  les autres sessions de cet accès ; tout lien d'invitation ou de réinitialisation encore ouvert
  cesse de fonctionner, et les jetons API de l'accès prennent fin.

### Connexion avec OpenID Connect

Avec le module **Connexion avec OpenID Connect** (désactivé par défaut), les membres se connectent
avec le compte d'un service de connexion qui parle OpenID Connect : Keycloak, Authentik, Zitadel,
Nextcloud, Microsoft Entra, Google ou le compte auprès du service d'hébergement qui exploite
l'instance. Zäme est un client ordinaire et générique ; rien n'est propre à un produit.

![Connexion avec OpenID Connect](screenshots/fr/49-oidc.png "« Connexion avec OpenID Connect » : adresse du service de connexion, ID et secret client, et les adresses à enregistrer auprès du service.")

* La page de connexion affiche **Se connecter avec <nom>** (le libellé du bouton défini sur la page
  des paramètres, sinon le nom du service). Zäme ne crée jamais d'accès ainsi : un accès est
  *associé* à un compte auprès du service. Un membre l'associe une fois sous **Mes données →
  Connexion avec …** (d'abord son mot de passe et, si elle est activée, le code de l'application,
  puis la page de connexion du service) et peut y supprimer l'association. Un service d'hébergement
  associe lui-même les accès de ses instances.
* Les rôles, les autorisations et les données du membre restent dans Zäme. Avec la connexion à deux
  facteurs, Zäme demande quand même le code après le service. Un accès inactif ou un membre sorti
  n'entre pas non plus ainsi ; un compte inconnu reçoit une réponse neutre.
* En option (**associer par l'adresse e-mail**, désactivé par défaut : *Associer lors de la première
  connexion par l'adresse e-mail confirmée*), la première connexion associe l'accès elle-même, mais
  seulement si le service indique l'adresse comme confirmée et qu'exactement un accès actif l'a.
* En option, **pas de connexion par mot de passe pour les accès associés** (décocher *Les logins
  associés peuvent aussi se connecter avec le mot de passe*) : ils ne se connectent plus que par le
  service, et le formulaire du mot de passe est replié sur la page de connexion. Les accès sans
  association gardent leur mot de passe, pour que personne ne se retrouve bloqué.
* Se déconnecter de Zäme déconnecte aussi du service s'il le propose (RP-initiated logout) ; un
  service avec back-channel logout termine la session dans Zäme quand la personne s'y déconnecte.
* Configuré par un·e administrateur·trice sous **Administration → Connexion avec OpenID
  Connect** (l'enregistrement demande son propre mot de passe et le deuxième facteur), par l'exploitant dans
  la configuration de l'instance (`ZAEME_OIDC__ISSUER`, `__CLIENT_ID`, `__CLIENT_SECRET` …) ou par
  un service d'hébergement via `PUT /api/instance/oidc` ([HOSTING.md](HOSTING.md)) ; ces deux
  derniers sont affichés en lecture seule, et le module ne peut alors pas être désactivé sur la page
  *Modules*.
* La page demande l'adresse du service (**issuer**), l'**ID client** et le **secret client** ;
  laissez le secret vide pour un **client public** (PKCE seulement, authentification du client
  *aucune*). Elle définit aussi le **libellé du bouton**, les scopes (par défaut
  `openid email profile`) et la manière dont Zäme s'authentifie auprès du token endpoint
  (`client_secret_basic`, `client_secret_post` ou aucune). Si vous passez à un autre service ou à un
  autre client, saisissez à nouveau le secret. Le secret est enregistré chiffré sur le serveur et
  n'est plus jamais affiché.
* **Tester la connexion** vérifie que le service répond, que ses clés de signature peuvent être lues
  et que le secret enregistré peut encore être déchiffré. La page indique aussi combien d'accès
  sont associés.
* **Supprimer le service de connexion** : tout le monde se connecte de nouveau avec nom
  d'utilisateur et mot de passe. Les associations sont conservées au cas où le service serait
  configuré à nouveau plus tard.
* Un accès sans mot de passe (créé par un service d'hébergement) ne peut ni s'associer ni supprimer
  son association sous *Mes données*, car cela demande le mot de passe ; un·e
  administrateur·trice crée un lien de réinitialisation pour qu'il en reçoive un.
* Associer et supprimer l'association figurent dans le journal des événements ; l'export des
  données personnelles montre le compte associé.

**Enregistrer Zäme auprès du service** (la page des paramètres affiche ces adresses) : un client
avec *Authorization Code* et PKCE (S256), normalement confidentiel (avec un secret client), ou
public sans secret ; scopes `openid email profile`,

* URI de redirection (redirect URI) `https://<instance>/login/oidc`,
* après la déconnexion (post logout redirect URI) `https://<instance>/`,
* facultatif, l'URI de back-channel logout `https://<instance>/api/auth/oidc/backchannel-logout`.

L'instance a besoin de son adresse publique (`ZAEME_BASE_URL`). Saisir l'issuer exactement comme le
service le nomme dans `/.well-known/openid-configuration` (dans Keycloak l'adresse du realm). Zäme
n'accepte que des jetons d'identité signés avec RS256, PS256 ou ES256 et n'atteint le service
qu'en https et jamais dans un réseau privé (sauf si l'exploitant l'autorise). Détails :
[ARCHITECTURE.md](ARCHITECTURE.md) et, pour un service d'hébergement, [HOSTING.md](HOSTING.md).

### L'aperçu

![Aperçu pour un membre du comité](screenshots/fr/02-dashboard-admin.png "L'aperçu s'adapte aux rôles de la personne connectée. Le comité et la caisse voient les chiffres des membres et des finances.")

La page d'accueil (**Aperçu**) montre ce qui compte pour la personne connectée :

* **Tout le monde :** sa propre carte d'affiliation (avec une date de sortie annoncée) et ses
  factures ouvertes ; avec le module Groupes, les prochaines séances et les sondages de dates
  ouverts de ses groupes.
* **Comité, caissier·ère, administrateur·trice** (qui voit la liste des membres) : membres
  actuels, demandes d'adhésion et démissions annoncées, membres par catégorie et les démissions en
  attente avec leur date.
* **Caisse, comité, vérification des comptes :** soldes de la caisse et de la banque, résultat de
  l'exercice en cours et créances ouvertes. Si quelqu'un a modifié la comptabilité à la main et l'a
  rendue invalide, un avertissement s'affiche ici.
* **Avec le module Assemblée générale :** la prochaine assemblée à laquelle vous êtes convoqué·e,
  avec date, lieu et votre réponse (ou un rappel de répondre), et un lien vers la convocation et
  l'ordre du jour.
* **Avec le module Ménages :** les factures ouvertes du ménage qui vous couvrent, marquées comme
  adressées à la personne de contact du ménage (en lecture seule).
* **Avec le module Frais** (caissier·ère, administrateur·trice) : *Notes de frais en cours*, les
  plus anciennes notes à vérifier avec leur nombre et leur montant, et les notes approuvées pas
  encore remboursées.
* **Avec le module Engagements et salaires :** pour le·la caissier·ère, les vérificateur·trice·s
  des comptes et l'administrateur·trice, une carte *Salaires* avec les principaux avertissements,
  les projets et les salaires pas encore versés ; les employé·e·s avec un accès voient leur dernier
  décompte (*Mon salaire*).
* **Avec le module Inventaire :** ce que vous avez emprunté ; qui lit la liste des membres voit ce
  qui est prêté en ce moment (le plus ancien prêt d'abord), avec des liens vers les objets.
* **Avec le module Documents :** les documents les plus récents que vous pouvez voir, avec un lien
  vers le fichier.

## Libre-service pour les membres

Chaque membre, même sans rôle supplémentaire, peut faire ce qui suit sous **Mes données** :

![Mes données](screenshots/fr/03-me.png "« Mes données » : les membres tiennent leurs coordonnées à jour et consultent leurs factures.")

* **Modifier ses coordonnées** : nom, adresse (le pays en code à deux lettres comme CH), e-mail,
  téléphone, date de naissance, la **langue des lettres et e-mails** (factures, rappels et
  convocations arrivent alors dans cette langue, sinon dans celle de l'association), avec le module
  Frais l'**IBAN pour le remboursement des frais** (Zäme le vérifie), et les champs supplémentaires
  que le comité a rendus modifiables pour les membres (par exemple l'instrument).
* **Consulter son affiliation** : numéro, catégorie, statut, dates d'entrée et de sortie, fonction,
  les champs supplémentaires seulement visibles, son **ménage** (et qui en reçoit les factures) et
  son accès avec ses rôles. Ces champs sont en **lecture seule** pour les membres ; seul le comité
  les modifie, et c'est le serveur qui le vérifie, pas seulement le formulaire. Les notes internes
  du comité et la case *Pas de rappels* ne sont pas affichées dans l'application (mais font partie
  de l'export des données, voir plus bas).
* **Consulter ses factures** et ouvrir chacune avec sa section paiement QR, pour l'imprimer ou la
  scanner dans l'e-banking ; avec le module Ménages aussi les factures adressées à son ménage qui le
  couvrent, en lecture seule.
* **Changer son mot de passe** et activer la **connexion à deux facteurs**.
* **Se désabonner des circulaires** (*Pas de circulaires par e-mail*), les e-mails du comité à de
  nombreux membres.
* **Avec les modules activés :** *Mes groupes* avec des liens vers *Mes dates* et vers *Carnets
  d'adresses et qui voit mes coordonnées* ; ses notes de frais (voir *Notes de frais*) ; *Mes
  emprunts* (Inventaire) ; les documents de l'association destinés à tous les membres (Documents) ;
  *Mes dons* par année avec l'attestation de dons en PDF pour la déclaration d'impôt (Dons) ; ses
  décomptes de salaire et chiffres annuels (Engagements et salaires) ; l'association de son accès
  au service de connexion (Connexion avec OpenID Connect).
* **Exporter toutes ses données** (*Exporter mes données*) dans un fichier JSON. Il contient la
  fiche de membre complète, l'accès (rôles et date de création, jamais le mot de passe), toutes les
  écritures qui le concernent, les entrées du journal des événements à son sujet (rappels, e-mails,
  activation et désactivation des deux facteurs …), les circulaires reçues et ce que chaque module
  conserve à son sujet, aussi les modules désactivés : groupes avec leurs messages, réponses et
  votes aux sondages, l'abonnement au calendrier, convocations aux assemblées avec réponse et
  présence, inscriptions aux événements, notes de frais, ménage, prêts, dons et attestations,
  jetons API, le compte OpenID associé et les salaires. Si la partie d'un module ne peut pas être
  lue, l'export est quand même livré et nomme le module manquant. C'est la mise en œuvre du droit
  d'accès selon l'art. 25 de la loi sur la protection des données (LPD). **Remarque pour le
  comité :** l'export contient tout ce qui figure dans la fiche du membre, y compris les *notes
  internes* et les champs supplémentaires réservés au comité. N'y écrivez que ce que vous pourriez
  montrer au membre.
* **Démissionner** en ligne, tant que l'affiliation est active ; la date de sortie apparaît alors
  sous *Affiliation* et sur l'aperçu.

### Démission selon l'art. 70 CC

![Démissionner](screenshots/fr/04-resign.png "Avant de confirmer, le membre voit exactement quand la démission prend effet.")

Selon la loi, un membre peut toujours démissionner moyennant un **préavis de six mois pour la fin
de l'année civile** ou de l'exercice administratif (art. 70, al. 2, CC). Les statuts peuvent
raccourcir ce délai, mais pas le prolonger. Zäme calcule automatiquement la date de sortie et
l'affiche avant la confirmation. Exemples :

| Annoncée le | Préavis | Effet au |
|---|---|---|
| 30 juin 2026 | 6 mois | 31.12.2026 |
| 1er juillet 2026 | 6 mois | 31.12.2027 |
| n'importe quel jour | 0 mois (les statuts permettent de sortir en tout temps) | le jour même |

Le délai et l'exercice se règlent dans les **Paramètres**. Le comité voit les démissions annoncées
dans l'aperçu. Une fois la date atteinte, le statut passe automatiquement à « Sorti·e ».

### Ce qu'un membre ne voit pas

![Accès refusé](screenshots/fr/19-forbidden.png "Un simple membre qui tente d'ouvrir la liste des membres obtient « Accès refusé ».")

Les pages sans droit d'accès n'apparaissent pas dans la navigation. Qui les ouvre quand même par
leur URL obtient **« Accès refusé »**. Le même contrôle s'applique à chaque action, y compris aux
factures et sections paiement QR des autres membres.

La barre de menu en haut affiche à tout le monde **Aperçu**, **Mes données** et, avec son module,
**Frais**. Un membre sans rôle au comité trouve juste à côté les pages de l'association : *AG*,
*Documents*, *Groupes*, *Dates*, *Événements* et *Carnets d'adresses* (chacune seulement avec son
module). Le comité, le·la caissier·ère, les vérificateur·trice·s des comptes et les
administrateur·trice·s ont à la place des sections déroulantes :

* **Association** : AG, Documents, Groupes, Dates, Événements, Carnets d'adresses
* **Membres** : Membres, Inventaire
* **Finances** : Comptabilité, Factures, Comptes annuels, Salaires
* **Administration** : Accès, Paramètres, Modules, Calendriers et carnets d'adresses, Connexion
  avec OpenID Connect, Données & sauvegarde, Jetons API

Vous ne voyez que ce que vous pouvez ouvrir ; une section avec une seule entrée est un simple lien.
Une seule section est ouverte à la fois ; elle se ferme quand vous choisissez une page, cliquez
ailleurs ou appuyez sur Échap. Sur le téléphone, tout se trouve derrière le bouton ☰ et les sections
s'ouvrent sur place.

![Vue mobile](screenshots/fr/18-mobile.png "L'interface fonctionne sur téléphone. Le menu se replie derrière le bouton ☰.")

## Rôles et droits

Chaque accès est lié à exactement un membre et a toujours le rôle **Membre**. D'autres rôles
ajoutent des droits :

| Droit | Membre | Comité | Caissier·ère | Vérificateur·trice | Administrateur·trice |
|---|:-:|:-:|:-:|:-:|:-:|
| Ses propres données et factures, export, démission | ✓ | ✓ | ✓ | ✓ | ✓ |
| Voir la liste des membres | | ✓ | ✓ | | ✓ |
| Saisir et modifier les membres | | ✓ | | | ✓ |
| Consulter la comptabilité et les rapports | | ✓ | ✓ | ✓ | ✓ |
| Comptabiliser, facturer, saisir les paiements, clôturer l'exercice | | | ✓ | | ✓ |
| Sauvegarde et synchronisation git | | | ✓ | | ✓ |
| Créer des groupes, choisir leurs responsables, écrire aux groupes automatiques (module *Groupes*) | | ✓ | | | ✓ |
| Envoyer des circulaires par e-mail (module *E-mail*) | | ✓ | | | ✓ |
| Préparer les assemblées générales, convoquer, saisir présence, décisions et procès-verbal (module *Assemblée générale*) | | ✓ | | | ✓ |
| Tenir l'inventaire et prêter (module *Inventaire*) | | ✓ | | | ✓ |
| Classer les documents de l'association et lire ceux du comité (module *Documents*) | | ✓ | | | ✓ |
| Télécharger le carnet d'adresses de tous les membres (module *Carnets d'adresses*) | | ✓ | ✓ | | ✓ |
| Créer des jetons API pour d'autres programmes, lecture seule (module *Jetons API*) | | ✓ | ✓ | | ✓ |
| Publier des événements et voir toutes les listes d'inscription (module *Événements* ; les responsables d'un groupe pour les événements de leur groupe) | | ✓ | | | ✓ |
| Voir les engagements et décomptes de salaire (module *Engagements et salaires* ; les employé·e·s voient les leurs) | | | ✓ | ✓ | ✓ |
| Saisir des engagements, établir et comptabiliser les salaires (module *Engagements et salaires*) | | | ✓ | | ✓ |
| Gérer les accès et les rôles, modifier les paramètres | | | | | ✓ |

![Accès et rôles](screenshots/fr/15-logins-roles.png "« Accès & rôles » : les administrateurs attribuent les rôles par cases à cocher. Le tableau en dessous explique chaque rôle.")

* *Gérer les accès et les rôles, modifier les paramètres* comprend aussi l'activation et la
  désactivation des modules, les pages *Connexion avec OpenID Connect* et *Calendriers et carnets
  d'adresses*, et la saisie du remote git.
* Le ou la **vérificateur·trice des comptes** peut lire tous les livres et rapports, mais ne peut
  rien modifier et ne voit pas la liste des membres. Ce dont la révision a besoin reste visible :
  les noms sur les écritures, les notes de frais et les dons, et avec Engagements et salaires les
  données des employé·e·s (adresse, date de naissance, numéro AVS, IBAN).
* Le tableau *Que peuvent faire les rôles ?* sur *Accès & rôles* ne liste que les droits des modules
  activés. Le badge *2FA* marque les accès avec connexion à deux facteurs, *Invitation en attente*
  ceux dont le mot de passe n'a pas encore été défini.
* Le dernier administrateur actif ne peut pas être retiré : on ne peut donc pas se bloquer soi-même.
* Désactiver un accès (décocher *Actif*) prend effet immédiatement, même dans les sessions déjà
  ouvertes. Son lien de calendrier personnel cesse de fonctionner et ses jetons API prennent fin
  définitivement.

## Gérer les membres

![Liste des membres](screenshots/fr/05-members.png "Liste des membres avec recherche, filtres par statut et catégorie, et export CSV.")

La liste des membres (**Membres**) montre les **membres actuels** (statut *Membre* et *Démission
annoncée*), à moins que vous ne choisissiez un autre statut ou *Tous*, et se filtre par catégorie.
La recherche porte sur le numéro, le nom, la localité, l'e-mail, le téléphone et les valeurs des
champs supplémentaires (par exemple toutes les *Trompettes*). Chaque ligne indique la catégorie, le
statut (avec la date de sortie), la fonction et le nom d'accès, s'il y en a un. Avec le module
E-mail, **E-mail à cette sélection** ouvre une circulaire aux membres du statut et de la catégorie
choisis.

L'**export CSV** télécharge **tous** les membres de tous les statuts (pas seulement la liste
filtrée), avec tous les champs sauf les notes internes et avec les champs supplémentaires comme
colonnes `custom.<clé>`. Il s'ouvre directement dans Excel ; filtrez-y par la colonne du statut,
par exemple pour les convocations ou les listes de présence et de vote.

**+ Ajouter un membre** (comité, administrateur·trice) ouvre un formulaire de membre vide. Seuls le
prénom et le nom sont obligatoires ; un nouveau membre commence comme *Membre* dans la première
catégorie, avec la date du jour comme date d'entrée et le pays CH, et reçoit le prochain numéro
libre (`M0001`, `M0002` …). Une adresse e-mail ne peut appartenir qu'à un seul membre, aussi au
sein d'une famille, car elle sert aussi à se connecter.

![Page d'un membre](screenshots/fr/06-member-detail.png "Page d'un membre : données personnelles, affiliation, accès, factures et historique complet des modifications.")

Sur la page d'un membre :

* le **comité** modifie les données personnelles et l'affiliation (catégorie, statut, dates d'entrée
  et de sortie, fonction telle que « Présidente », notes internes, *Pas de rappels*) ainsi que les
  **champs supplémentaires**,
* un·e **administrateur·trice** crée l'**accès** (voir *Connexion*) : un nom d'utilisateur proposé,
  d'éventuels rôles supplémentaires, et l'invitation par e-mail ou sous forme de lien affiché une
  seule fois ; *Créer un nouveau lien d'invitation/de réinitialisation* et *Modifier les rôles* pour
  un accès existant,
* le·la **caissier·ère** (ou un·e administrateur·trice) établit une **facture individuelle** (texte,
  montant, date, échéance), par exemple pour l'inscription à la course annuelle, avec le module
  Cotisations des membres. Elle reçoit une QR-facture, est archivée et rappelée comme une facture de
  cotisation ; son produit est comptabilisé sur *Cotisations des membres* (passez une écriture de
  transfert pour le montrer ailleurs),
* toutes les personnes qui voient la liste des membres consultent l'**historique des
  modifications** : les 20 dernières modifications de cette fiche, avec la personne et la date,
  tirées de git (l'historique complet reste dans le dépôt de données).

**Statuts :** Adhésion demandée · Membre · Démission annoncée · Sorti·e · Exclu·e · Décédé·e · Externe (non membre, voir *Notes de frais*).

**Conservation :** les données des anciens membres ne peuvent être supprimées qu'après l'échéance du
délai de conservation. Par défaut, il est de 5 ans après la sortie, comme le prévoit l'art. 61a CC
pour les associations inscrites. Le délai court à partir de la **date de sortie** : pour un membre
exclu ou décédé, saisissez-la sur la page du membre, sinon il ne commence jamais. Une fois le délai
écoulé, la page du membre affiche **Supprimer les données personnelles** (comité,
administrateur·trice). En un seul commit, cela supprime le fichier du membre, l'accès avec sa
connexion à deux facteurs et ses jetons API, et ce que les modules conservent sur la personne
(appartenance aux groupes, liens de ménage, prêts rendus, lien de calendrier, association OpenID
Connect). La suppression est refusée, avec la raison, tant que la personne a encore un objet de
l'association (module *Inventaire* : le prêt indique qui le détient), a un engagement en cours ou
des décomptes de salaire à conserver 10 ans (module *Engagements et salaires*), ou tant qu'un module
qui détient des données à son sujet manque. Ses écritures et pièces restent, y compris les PDF de
factures archivés avec nom et adresse, car les livres et les pièces doivent être conservés 10 ans
(art. 958f CO) ; les écritures gardent le numéro de membre. Les versions antérieures de la fiche
restent dans l'historique git, la trace inaltérable des livres, et dans les sauvegardes existantes :
c'est pourquoi l'accès au dépôt doit rester limité au comité.

**Importer des membres** en nombre se fait une fois, par la personne qui exploite le serveur, en
ligne de commande : `zaeme import-members <répertoire de données> membres.csv`. Le fichier est en
UTF-8 (comme Excel enregistre *CSV UTF-8*), séparé par des points-virgules, des virgules ou des
tabulations, avec une ligne d'en-tête reprenant les noms de colonnes de l'export CSV (`first_name`,
`last_name`, `street`, `postcode`, `city`, `email`, `category`, `joined` …, et `custom.<clé>`). Les
colonnes inconnues et `id` sont ignorées : chaque membre reçoit un nouveau numéro. Les dates peuvent
s'écrire `2026-03-01` ou `01.03.2026`. L'import se fait en entier ou pas du tout : si une ligne est
invalide (catégorie inconnue, date erronée, adresse e-mail déjà utilisée), rien n'est importé et
l'erreur nomme le problème. Il n'y a pas d'import dans l'application web.

### Champs supplémentaires pour les membres

Sous **Paramètres → Champs supplémentaires pour les membres**, l'administratrice crée les champs
dont l'association a besoin, par exemple *Instrument*, *Numéro de licence* ou *Taille de t-shirt*.
Chaque champ a une désignation, un type (texte, nombre, date ou sélection dans une liste séparée
par des virgules) et précise ce que le membre en voit :

| Pour le membre | Comité | Membre |
|---|---|---|
| comité seulement | voit et modifie | ne le voit pas dans l'application |
| visible | voit et modifie | le voit sous *Affiliation* |
| visible et modifiable | voit et modifie | le modifie sous *Mes données* |

Les champs figurent sur la page du membre et comme colonnes `custom.<clé>` dans l'**export CSV** ;
`zaeme import-members` lit les mêmes colonnes. L'export des données d'un membre (art. 25 LPD)
contient toujours toutes les valeurs, aussi celles des champs réservés au comité. Pour supprimer un
champ, videz sa désignation : les valeurs déjà saisies restent dans les données des membres, dans
l'export CSV et dans l'export des données, et la page du membre les affiche comme valeurs de champs
supprimés. Si les options d'une sélection ou le type d'un champ changent, une valeur saisie
auparavant reste jusqu'à ce que quelqu'un la modifie.

### Ménages

![Ménages](screenshots/fr/32-households.png "« Ménages » : les membres qui vivent ensemble reçoivent une seule facture de cotisation adressée à leur personne de contact.")

Avec le module **Ménages**, le comité regroupe des membres qui vivent ensemble, par exemple une
famille ou un couple, en un **ménage** (*Membres → Ménages*). Chaque ménage a un nom et une
**personne de contact** qui reçoit la facture du ménage ; le comité peut modifier les deux en tout
temps.

* Un membre fait partie d'**un seul ménage à la fois**. *Enregistrer un ménage* sur la page d'un
  membre ou sur la page des ménages en crée un avec ce membre comme personne de contact ; vous
  ajoutez ensuite d'autres membres sur la page du ménage.
* **Retirer** un membre du ménage conserve le lien avec une date de fin : la page du ménage
  indique les anciens membres avec *depuis* et *jusqu'au*, l'historique des modifications chaque
  étape. Si la personne de contact part, le membre suivant devient personne de contact.
* La page du membre affiche le ménage et ses membres, ainsi que les factures adressées au ménage
  pour ce membre. Le membre voit son ménage sous *Affiliation* et dans l'export de ses données.
  Un membre qui n'est pas la personne de contact voit aussi les factures du ménage qui le couvrent,
  sous *Mes factures* et, tant qu'elles sont ouvertes, sur l'*Aperçu* : en lecture seule, avec la
  personne de contact comme destinataire (la facture elle-même, son code QR et son PDF restent
  chez la personne de contact, qui la paie).
* Sous **Paramètres → Catégories de membres & cotisations**, une catégorie peut être marquée **par
  ménage** (p. ex. *Membre famille*) : sa cotisation est facturée une fois par ménage et non par
  membre (comment la facture du ménage est composée : voir *Les cotisations en un clic*).
* La page du ménage liste les **factures au ménage** (pour qui voit la comptabilité) et ses 20
  dernières modifications. Les ménages dont plus personne ne fait partie sont listés à part comme
  *Ménages dissous*.
* Quand les données d'un ancien membre sont supprimées après le délai de conservation, ses liens
  disparaissent aussi ; un ménage resté sans personne est supprimé.

### Inventaire

Avec le module **Inventaire**, le comité tient la liste de ce qui appartient à l'association
(*Membres → Inventaire* dans le menu) : instruments, costumes, uniformes,
matériel. Chaque objet a un numéro (`I0001`), une désignation, une catégorie, un numéro de série,
une valeur (p. ex. pour l'assurance), un emplacement et des remarques. La liste peut être recherchée
et filtrée par catégorie ainsi que par *prêtés*, *disponibles* ou *hors service* ; elle indique la
valeur totale et s'exporte en CSV.

![Inventaire](screenshots/fr/38-inventory.png "« Inventaire » : les objets de l'association avec catégorie, valeur et qui les a empruntés.")

* **Prêter** : sur la page de l'objet, choisissez le membre et la date (et une remarque comme *avec
  étui*). Un objet est prêté à un seul membre à la fois, uniquement à des membres actuels et jamais
  avec une date dans le futur.
* **Reprendre** : *Enregistrer le retour* avec la date. Le prêt reste sur la page de l'objet avec
  *depuis* et *jusqu'au* : on voit qui l'avait auparavant ; chaque étape est aussi un commit.
* **Mettre hors service** au lieu de supprimer : ce qui est vendu, cassé ou perdu est mis *hors
  service* (seulement après le retour). L'objet garde sa page et son historique et peut être
  réintégré dans l'inventaire.
* La **page du membre** indique ce que le membre a emprunté et avait emprunté. Le membre voit ses
  propres prêts sous **Mes données** (objet, numéro de série, depuis, jusqu'au ; ni la valeur ni les
  remarques du comité) et dans l'export de ses données, même lorsque le module est désactivé.
* L'inventaire est visible pour qui voit la liste des membres (comité, caissier·ère) ; le modifier
  demande le droit *Tenir l'inventaire et prêter* (comité, administrateur·trice). L'inventaire ne
  fait pas partie de la comptabilité : un achat est comptabilisé comme d'habitude, la valeur sert
  ici d'information.

## Comptabilité

![Comptabilité](screenshots/fr/07-finance.png "« Comptabilité » : soldes de tous les comptes de l'exercice choisi et dernières écritures.")

La comptabilité est une **vraie comptabilité en partie double** au format ouvert
[beancount](https://beancount.github.io/). La plupart des associations n'ont besoin que d'une
comptabilité simplifiée (art. 957, al. 2, CO) : au quotidien, on saisit donc simplement une
**Recette** ou une **Dépense**. Le bilan et le compte de résultat en découlent automatiquement.

### Saisir une écriture

![Saisir une dépense](screenshots/fr/08-book-expense.png "Saisir une dépense : date, montant, libellé, compte de paiement et type de dépense. Un justificatif peut être joint.")

| Formulaire | Demande | Usage typique |
|---|---|---|
| **Recette** | compte d'encaissement + type de recette | dons, produits de manifestations, subventions |
| **Dépense** | compte de paiement + type de dépense | loyer, matériel, frais bancaires |
| **Écriture (débit/crédit)** | compte au débit + compte au crédit | bilan d'ouverture, versement d'espèces à la banque, régularisations |

* Les montants peuvent être saisis à la suisse, par exemple `1'234.50` ou `12,30`.
* Joindre un **justificatif** : un PDF, une photo (JPEG, PNG, WebP) ou un fichier texte (TXT, XML,
  CSV), jusqu'à 15 Mo. Il est enregistré avec l'écriture sous `documents/<année>/` et versionné
  dans git. Les photos (JPEG, PNG, WebP) sont redressées et réduites à 2000 pixels au plus, pour que
  dix ans de conservation ne gonflent pas l'archive ; les PDF restent tels qu'ils ont été
  téléversés. La position, l'appareil photo et les autres métadonnées sont supprimés. Les photos
  HEIC (le format propre de l'iPhone) sont refusées avec l'indication de les téléverser en JPG ou
  en PDF : Zäme ne pourrait ni les réduire ni en retirer la position. Une photo choisie dans le
  navigateur, l'iPhone l'envoie de toute façon en JPEG.
* **Partenaire (facultatif)** nomme l'autre partie (la commune, un fournisseur) ; le journal
  l'affiche à côté du libellé.
* **Comptabiliser & suivante** enregistre et ouvre aussitôt un formulaire vide pour l'écriture
  suivante.
* La page de la pièce affiche directement un justificatif photo et propose **Ouvrir** et
  **Télécharger** pour tout justificatif. Dans le journal, un 📎 marque les écritures avec
  justificatif.

### Pièces, extournes et grand livre

![Pièce comptable](screenshots/fr/10-voucher.png "Chaque écriture est une pièce numérotée avec débit et crédit, la personne qui l'a saisie et son emplacement dans le journal.")

* Chaque écriture reçoit un **numéro de pièce continu** (`2026-0001`, `2026-0002`, …).
* Les écritures ne sont **jamais modifiées ni supprimées**. Une erreur se corrige avec
  **Extourner** : Zäme passe l'écriture exactement inverse, puis on comptabilise à nouveau
  correctement. La comptabilité reste ainsi vérifiable, comme l'exigent les principes de régularité
  (art. 957a CO).
* **Extourner** demande un **motif** (il entre dans le libellé de l'extourne) et une **date** (par
  défaut celle du jour ; elle doit se situer dans une période ouverte). La pièce et son extourne
  renvoient l'une à l'autre, et le journal affiche les écritures extournées barrées. Une extourne
  ne peut pas être extournée elle-même : comptabilisez plutôt l'écriture à nouveau. Certaines
  écritures d'un module refusent l'extourne tant que quelque chose en dépend, par exemple
  l'approbation d'une note de frais ou un décompte de salaire déjà versé (extournez d'abord le
  versement).
* Avant chaque enregistrement, beancount vérifie la comptabilité. Si une écriture la rendait
  invalide (non équilibrée, compte inconnu, période déjà clôturée), elle est refusée et rien n'est
  enregistré.

![Grand livre](screenshots/fr/09-account-ledger.png "Grand livre du compte bancaire avec report de solde et solde courant.")

Le **Journal** liste toutes les écritures d'un exercice. En choisissant un compte, on obtient son
grand livre avec report de solde et solde courant. Les deux peuvent être exportés en CSV. Si un
projet est aussi choisi, le grand livre ne montre que ses écritures, et donc aucun solde.

### Plan comptable

Le plan comptable par défaut suit la numérotation du **plan comptable PME** suisse, que les
caissiers et les vérificateurs connaissent : 1xxx actifs, 2xxx capitaux étrangers et fortune de
l'association, 3xxx produits, 4xxx–6xxx charges (sauf 6950 *Produits financiers*, qui est un
produit, comme dans le plan comptable PME), 8xxx impôts et éléments extraordinaires. De nouveaux
comptes (un numéro de 3 à 6 chiffres pas encore utilisé) peuvent être ouverts en tout temps sous
**Plan comptable** ; renommer ou fermer un compte n'est pas possible dans l'application. Les
créances sont tenues automatiquement par membre. Une association créée en français reçoit un plan
comptable en français.

Les champs *Encaissé sur* / *Payé depuis* des formulaires, la saisie d'un paiement, l'import
bancaire et le remboursement des notes de frais ne proposent que les **comptes de trésorerie** de
l'association : 1000 *Caisse* et 1020 *Banque* dans le plan par défaut. Un deuxième compte bancaire
ou d'épargne ouvert sous *Plan comptable* est disponible dans le formulaire **Écriture
(débit/crédit)**, mais n'est pas un compte de trésorerie. Pour qu'il le devienne, la personne qui
s'occupe du répertoire de données ajoute la ligne `role: "money"` sous son entrée `open` dans
`ledger/accounts.beancount`.

### Projets (centres de coûts)

![Projets](screenshots/fr/33-projects.png "« Projets » : produits, charges et résultat par projet ou centre de coûts pour l'exercice, avec export CSV.")

Un projet, c'est tout ce dont le comité veut voir le résultat à part : la fête d'été, le concert
annuel, la section des jeunes, un fonds pour de nouveaux uniformes. Le caissier ou la caissière
les saisit sous *Comptabilité → Projets* (une désignation ; la clé, p. ex. `fete-d-ete`, en est
tirée), puis en choisit un dans le champ **Projet** lors de la saisie d'une recette ou d'une
dépense, d'une ligne de l'import bancaire ou de l'approbation d'une note de frais. Le champ
n'apparaît que lorsqu'il existe des projets.

* Le projet figure dans la comptabilité comme tag beancount **`#projekt-<clé>`** sur l'écriture ;
  d'autres outils beancount (Fava, `bean-query`) peuvent aussi filtrer par projet.
* *Comptabilité → Projets* et les **comptes annuels** montrent **produits, charges et résultat par
  projet** pour l'exercice, puis la ligne *Sans projet* et le total, qui correspond au compte de
  résultat. **CSV** exporte le même tableau ; un clic sur un projet ouvre ses écritures dans le
  journal, qui peut aussi être filtré par projet (son export CSV a une colonne projet).
* Les écritures ne sont jamais modifiées, leur projet non plus. Un projet erroné se corrige sur la
  pièce avec **Changer de projet** : l'écriture est extournée (l'extourne garde l'ancien projet, qui
  revient ainsi à zéro) et comptabilisée à nouveau avec le nouveau projet, en un seul commit. Dans
  une période ouverte, les deux portent la date de l'écriture d'origine ; dans une période clôturée,
  celle du jour. Factures, paiements et autres écritures d'un module se corrigent à la main par
  extourne et nouvelle écriture.
* Un projet terminé est **clôturé** (décocher *actif*) : il n'est plus proposé lors de la saisie,
  mais reste dans les rapports des exercices où il a des écritures. Un projet avec des écritures ne
  peut pas être supprimé.
* Le comité et les vérificateurs des comptes lisent les résultats ; seul le caissier ou la caissière
  (et l'administrateur·trice) modifie la liste et comptabilise.

## Factures et QR-facture

![Factures](screenshots/fr/11-invoices.png "« Factures » : factures ouvertes ou toutes, et facturation des cotisations annuelles.")

### Les cotisations en un clic

Sous **Facturer les cotisations**, la caissière choisit la période, la date de facture, l'échéance
et les catégories de membres. Zäme crée alors une facture pour chaque membre de ces catégories qui
est membre actuel à la **date de facture**, avec la cotisation de la catégorie. Si la facturation
est relancée pour la même période, les membres déjà facturés sont ignorés.

* La **période** est un texte libre (`2026`, ou `2025/26` pour un exercice qui ne suit pas l'année
  civile) ; c'est à elle que se rapporte *déjà facturé*.
* Les catégories avec une cotisation sont cochées d'avance. Une catégorie à cotisation 0 (membres
  d'honneur, par exemple) ne reçoit jamais de facture.
* Le libellé est *Cotisation <période>*, à moins que vous n'en écriviez un. Sans échéance, les
  rappels comptent à partir de 30 jours après la date de facture.
* Les factures isolées se font ailleurs : une **facture individuelle** sur la page du membre, ou la
  facture de cotisation lors de l'acceptation d'une demande d'adhésion en ligne.

Avec le module **Ménages**, les membres d'un ménage reçoivent **une facture adressée à la personne
de contact**, avec leurs noms. Une catégorie *par ménage* compte une fois (la cotisation la plus
élevée de ce type si les membres sont dans différentes catégories par ménage), toute autre
catégorie une fois par membre, le tout sur la même facture. Un membre qui rejoint plus tard dans
l'année un ménage dans une catégorie *par ménage* est déjà couvert. Les membres sans ménage
reçoivent leur propre facture comme avant.

Chaque facture est une écriture (créance envers le membre, produit « cotisations »). Son statut
découle toujours de la comptabilité : **ouverte** · **en retard** · **partiellement payée** ·
**payée** · **extournée**.

**Annuler une facture :** une facture n'est jamais supprimée. Ouvrez son écriture (le numéro de
pièce sur la page de la facture) et cliquez sur **Extourner**, avec un motif. La facture est alors
*extournée*, et les éventuels frais de rappel sont extournés dans la même étape. Une facture
extournée ne figure plus dans la liste des factures ouvertes, l'impression groupée ni les rappels,
et l'import bancaire ne reconnaît plus sa référence. La prochaine facturation des cotisations pour
la même période facture à nouveau ce membre.

### Section paiement QR

![Facture avec section paiement QR](screenshots/fr/12-invoice-qr.png "Facture avec section paiement QR suisse. Les membres voient la même page pour leurs propres factures et peuvent l'imprimer ou la scanner dans l'e-banking.")

* La section paiement suit le standard suisse de la QR-facture et est libellée dans la langue du
  lecteur. Avec un IBAN normal, elle porte une **référence créancier (RF, ISO 11649)** ; avec un
  **QR-IBAN**, une **référence QR**.
* Les membres ouvrent leurs factures sous **Mes données** et peuvent payer en scannant le code.
* **PDF** sur la facture donne la lettre A4 avec la section paiement en bas, **Original** la copie
  archivée lors de l'émission, et **Imprimer** imprime la page telle qu'elle s'affiche.
* Les QR-factures nécessitent l'adresse de l'association et un IBAN ou QR-IBAN valable dans les
  *Paramètres*, et fonctionnent en CHF ou en EUR. D'ici là, la liste des factures affiche un
  avertissement avec un lien vers les paramètres, et les factures ne sont pas archivées.
* À côté de la lettre, la page de la facture montre la référence, l'écriture, les rappels envoyés
  (chacun avec son *Original*), les e-mails envoyés et les paiements, chacun lié à sa pièce.
* La caissière saisit les paiements reçus sur la facture : **Saisir un paiement** propose le
  montant ouvert et le compte *Banque* ; modifiez le montant pour un paiement partiel.

### Lettres PDF et impression groupée

* **PDF** sur une facture produit une lettre A4 : expéditeur, adresse placée pour une enveloppe à
  fenêtre suisse (fenêtre à droite ou à gauche, voir *Paramètres*), montants et, en bas, la section
  paiement QR à détacher. La lettre utilise la police DejaVu Sans, pour imprimer correctement des
  noms comme *Čapek* ou *Łukasz* ; la section paiement utilise Liberation Sans, comme l'exigent
  les directives de la QR-facture. Les adresses longues sont réduites pour rester dans la fenêtre.
* **Imprimer les factures ouvertes (PDF)** dans la liste des factures réunit toutes les factures
  ouvertes dans un seul PDF, trié par NPA et par nom, avec une page de garde indiquant le nombre et
  le total. Si l'e-mail est configuré, le bouton n'imprime que les lettres des membres sans adresse
  e-mail.
* Chaque lettre est rédigée dans la langue du membre (*Langue des lettres et e-mails* sur la page
  du membre), sinon dans celle de l'association.
* L'impression et l'e-mail produisent toujours la lettre à partir de la comptabilité (avec les
  éventuels frais de rappel et paiements). En plus, chaque nouvelle facture est **archivée une fois
  telle qu'elle a été émise** : le worker enregistre son PDF comme pièce justificative sous
  `documents/<année>/invoices/` (versionné, conservé 10 ans comme toutes les pièces). **Original**
  sur la facture l'ouvre, et l'écriture de la facture l'affiche comme pièce. Pour les factures
  antérieures à cette fonction, `zaeme archive-invoices <répertoire de données>` crée les PDF
  manquants, avec la mention « archivée après coup » sur la page (lettres de rappel aussi). Tant que
  l'IBAN ou l'adresse de l'association manque, le worker attend, afin que l'original ait toujours
  sa section paiement QR.

![Lettre PDF](screenshots/fr/21-invoice-pdf.png "Lettre PDF pour enveloppe à fenêtre, avec la section paiement QR en bas.")

### Rappels

**Factures → Rappels** liste les factures ouvertes dont le prochain niveau de rappel est échu. Par
défaut : un *rappel de paiement* 10 jours après l'échéance (gratuit), puis un *1er* et un *2e
rappel*, chacun 20 jours après le dernier délai, avec des frais de 5.00 et 10.00. Niveaux, jours et
frais se règlent dans les *Paramètres*.

* Cochez les factures, choisissez la date et cliquez sur **Créer les rappels**. Zäme enregistre
  chaque rappel, comptabilise d'éventuels frais sur la facture (ils font partie du montant dû et se
  paient avec la même référence QR ; le produit va sur *Autres produits*), fixe un nouveau délai et
  propose les lettres en un seul PDF (**Ouvrir les lettres de rappel**).
* La page de la facture montre les rappels envoyés ; un niveau n'est jamais envoyé deux fois. Chaque
  lettre de rappel est archivée telle qu'elle a été envoyée (`documents/<année>/reminders/`,
  **Original** à côté), et l'écriture des frais de rappel l'affiche comme pièce.
* Après un rappel, le membre a un **nouveau délai de paiement**, 20 jours par défaut (*Paramètres*,
  de 1 à 90 jours) ; le niveau suivant compte à partir de ce délai. Une facture sans échéance est
  considérée comme échue 30 jours après sa date de facture.
* Chaque niveau peut avoir sa propre **désignation** dans les *Paramètres*, et un niveau
  supplémentaire peut être ajouté dans la ligne vide.
* Chaque lettre est dans la langue du membre. Si *Envoyer par e-mail lorsqu'une adresse est connue*
  est coché (module E-mail), les membres avec une adresse la reçoivent par e-mail, et le PDF ne
  contient que les lettres à poster.
* La liste **Envoyés** sur la page des rappels garde les derniers lots : un clic imprime à nouveau
  un lot, avec les factures telles qu'elles sont maintenant (paiements reçus depuis compris).
  L'**Original** archivé sur la facture montre la lettre telle qu'elle est partie.
* Les membres marqués **Pas de rappels** (page du membre) sont ignorés.
* Le droit suisse ne prévoit pas de niveaux de rappel légaux. Ne facturez des frais de rappel que
  si les statuts ou le règlement des cotisations les prévoient.

![Rappels](screenshots/fr/20-reminders.png "« Rappels » liste les factures échues avec le prochain niveau et les frais.")

### Import bancaire

![Import bancaire](screenshots/fr/30-bank.png "« Importer un fichier bancaire » : téléverser des fichiers XML camt.052/053/054 de tout e-banking suisse et vérifier les paiements reconnus avant comptabilisation.")

Lorsque le module **Import bancaire** est activé, le·la caissier·ère télécharge l'extrait de compte
(camt.053), l'avis de crédit (camt.054) ou le relevé intrajournalier (camt.052) au format XML depuis
l'e-banking de n'importe quelle banque suisse et le charge sous *Comptabilité → Importer un fichier
bancaire*. Avant toute écriture, Zäme affiche chaque ligne avec une proposition :

* **Paiement de facture** : reconnu par la référence QR ou RF, par le numéro de facture dans le
  texte ou par le montant et le nom ; la page indique lequel. Un crédit groupé de nombreux
  paiements QR devient une ligne par paiement.
* **Remboursement de frais** (avec le module Frais activé) : argent versé pour une note de frais
  approuvée, reconnu au numéro de la note que le fichier de paiement pain.001 a transmis à la
  banque comme référence (ou trouvé dans le texte), ou au montant et à l'IBAN du membre. Il est
  comptabilisé comme remboursement de la note, qui est alors *payée*. Si le remboursement a déjà
  été comptabilisé à la main, Zäme le signale pour que la ligne ne soit pas comptabilisée deux fois.
  Un montant qui diffère de la note approuvée est laissé à comptabiliser à la main.
* **Versement de salaire** (avec le module Engagements et salaires activé) : le versement d'un
  décompte de salaire comptabilisé, reconnu au numéro du décompte (`L2026-0001`) que le fichier
  pain.001 a transmis comme référence, ou au montant et à l'IBAN de la personne employée. Il est
  comptabilisé comme versement, et le décompte est alors *payé*.
* **Autre écriture** : comptabilisée sur le compte que vous choisissez, un compte de produits ou de
  charges ou un compte du bilan (un transfert depuis l'épargne, par exemple), au besoin sur un
  projet.
* **Déjà importée** : ignorée. Chaque ligne bancaire n'est comptabilisée qu'une seule fois, même
  lorsque des extraits hebdomadaires et mensuels se chevauchent.
* **Non comptabilisable** : par exemple une monnaie étrangère, ou une date dans un exercice clôturé.

Des remarques sur une ligne signalent ce qui mérite un coup d'œil : un **paiement partiel** (ce qui
reste ouvert), un **paiement excédentaire** (la différence est créditée au membre), une facture
**déjà payée** (laissée non cochée : payée deux fois, ou saisie à la main ?) ou **extournée**
(comptabilisez l'argent comme produit ou remboursez-le).

Pour l'IBAN de l'association indiqué dans les paramètres, *Banque* (1020) est déjà choisi. La
première fois qu'un fichier provient d'un autre IBAN, vous choisissez le compte bancaire de la
comptabilité et pouvez demander à Zäme de le mémoriser. Cochez les lignes et comptabilisez-les : le
tout en un seul commit, et le fichier bancaire est enregistré une fois comme **pièce** de toutes ces
écritures sous `documents/<année>/bank/`, de sorte que chaque écriture ouvre son relevé. Les
factures ne sont attribuées que tant que le module Cotisations des membres est activé. **Annuler**
supprime un fichier chargé que vous ne voulez pas comptabiliser ; un fichier chargé mais jamais
confirmé est supprimé après une semaine et n'est jamais commité. La page de chargement liste les
dernières écritures importées.

### Envoi par e-mail

Si l'exploitant·e du serveur a configuré le SMTP (voir `config/zaeme.example.yaml`), Zäme envoie :

* les **factures** : *Envoyer les factures ouvertes par e-mail* envoie chaque facture ouverte en PDF
  à l'adresse du membre,
* les **rappels** : cochez *Envoyer par e-mail lorsqu'une adresse est connue* en les créant,
* les **invitations** pour un nouvel accès, avec le lien pour définir le mot de passe, et les
  liens de *Mot de passe oublié ?*,
* les **circulaires** à une sélection de membres (voir ci-dessous),
* les **messages de groupe, séances et sondages de dates** (voir *Groupes et dates*),
* les **convocations à l'assemblée générale** avec le fichier de calendrier, et les annulations,
* les confirmations d'**événements**, les avis de liste d'attente, l'obtention d'une place et les
  annulations,
* la confirmation à la personne qui **demande l'adhésion** et un avis à l'adresse de l'association,
* un avis de chaque nouvelle **note de frais** aux caissier·ère·s.

Chaque e-mail est rédigé dans la langue du membre (*Langue des lettres et e-mails*). Le service
d'arrière-plan envoie les e-mails et réessaie si le serveur de messagerie est indisponible. La page
des paramètres montre l'état de l'envoi, les envois échoués et un bouton **Envoyer un e-mail de
test**. Qui a reçu quel e-mail (sans le contenu) figure dans l'historique. Sans SMTP, tout
fonctionne par impression.

### Circulaires à une sélection de membres

![Circulaires](screenshots/fr/34-circular.png "« Circulaires » : filtrer les destinataires par statut, catégorie et groupe, vérifier l'aperçu avant envoi et expédier.")

**Membres → E-mail à cette sélection** (comité et administrateur·trice, avec le module E-mail)
ouvre la page *Circulaires* avec le filtre de la liste des membres. Vous choisissez les
destinataires par **statut** (par défaut : membres actuels), **catégorie** et, avec le module
Groupes, par **groupe**. Avant tout envoi, la page indique combien de membres recevront l'e-mail,
qui correspond au filtre mais n'a **pas d'adresse e-mail** (il lui faut une lettre) et qui s'est
**désabonné**. Rédigez ensuite l'objet et le texte, puis envoyez. Vous pouvez cocher plusieurs
statuts et catégories ; les membres décédés ne reçoivent jamais d'e-mail. Le bouton de la liste des
membres reprend son filtre de statut et de catégorie (pas une recherche par texte).

* Chaque e-mail se termine par une courte indication, dans la langue du membre, sur la manière de
  se désabonner sous *Mes données*. Les réponses arrivent à l'adresse de l'association.
* Les membres se désabonnent eux-mêmes avec *Pas de circulaires par e-mail* sous *Mes données*. La
  même case vaut pour les messages aux groupes automatiques. Ce choix et les circulaires reçues
  figurent dans l'export des données.
* Le service d'arrière-plan envoie les e-mails comme les factures. L'historique enregistre chaque
  circulaire (auteur·e, objet, filtre et numéros de membre des destinataires, pas le texte) et
  chaque distribution ; la page liste les circulaires envoyées avec le nombre de distributions.

## Demande d'adhésion en ligne

Si le module **Inscription en ligne** est activé, chacun·e peut postuler sous `/apply` (la page des
paramètres affiche l'adresse complète à placer sur votre site web). Le formulaire demande le prénom
et le nom, la rue, le NPA, la localité et l'e-mail (obligatoires) et, en option, le numéro, le
téléphone, la date de naissance et la langue des lettres et e-mails ; chaque catégorie est affichée
avec sa cotisation, et il y a de la place pour un message au comité. L'acceptation des statuts
n'est demandée que si un lien vers les statuts est défini, celle du traitement des données toujours
(avec un lien vers votre déclaration de protection des données si vous en indiquez une) ; l'heure de
chaque acceptation est conservée avec la demande. Un champ caché, un temps de saisie minimal et une
limite par adresse tiennent le spam à l'écart, sans service tiers.

![Formulaire d'adhésion](screenshots/fr/22-apply.png "Le formulaire public sous /apply, avec les liens vers les statuts et la déclaration de protection des données.")

* La demande apparaît comme membre avec le statut *Adhésion demandée* (l'aperçu les compte). Si
  l'e-mail est configuré, la personne reçoit une confirmation et l'adresse de l'association un avis.
* Sur sa page, le comité l'**accepte** avec la date d'entrée. Le·la caissier·ère ou un·e
  administrateur·trice peut en même temps facturer la cotisation de l'année (seulement si la
  catégorie en a une) ; un membre du comité sans le rôle caissier·ère l'accepte sans facture, et
  le·la caissier·ère facture plus tard.
* Si l'adresse e-mail appartient déjà à un membre, le formulaire public n'en dit rien (il ne doit
  pas révéler qui est membre), mais la demande affiche un avertissement et ne peut être acceptée
  qu'une fois la question clarifiée.
* **Refuser** supprime la fiche de la personne (elle n'est jamais devenue membre, il n'y a donc rien
  à conserver) ; le journal des événements note le refus avec le seul numéro.

![Demande en cours](screenshots/fr/23-application.png "Une demande sur la page du membre : le comité l'accepte, au besoin avec la facture de cotisation, ou la refuse.")

## Groupes et dates

Les groupes de travail, équipes et commissions (le chœur, la jeunesse, le comité de la fête) ont
leur propre espace sous **Groupes**. Le comité crée un groupe et choisit un·e ou plusieurs
**responsables** ; le comité ou les responsables en choisissent les membres (les responsables en
font toujours partie). Les responsables écrivent au groupe, planifient ses séances et tiennent sa
liste de membres ; seul le comité renomme un groupe, choisit ses responsables, définit son adresse
de liste et le supprime. Les membres lisent les messages, répondent aux séances et votent dans les
sondages de dates. Chaque membre voit les groupes dont il fait partie ; la page du groupe montre les
50 derniers messages et les 20 séances passées les plus récentes.

![Groupes](screenshots/fr/24-groups.png "« Groupes » : les groupes créés et les groupes automatiques pour tous les membres, le comité et chaque catégorie.")

En plus des groupes créés à la main, il existe des **groupes automatiques** qui se forment à partir
de la liste des membres : *tous les membres*, *le comité* et un groupe par catégorie de membres.
Seul le comité leur écrit. *Le comité* comprend les membres actuels dont l'accès a le rôle
**Comité** ; un·e caissier·ère ou un·e administrateur·trice sans ce rôle n'en fait pas partie.
Les membres qui ne souhaitent pas de circulaires cochent *Pas de circulaires par e-mail* sous *Mes
données* ; les messages de leurs propres groupes de travail leur parviennent toujours.

![Un groupe](screenshots/fr/25-group.png "Un groupe vu par sa responsable : écrire un message, planifier une séance ou un sondage de dates, choisir les membres.")

* Les **messages** restent enregistrés dans Zäme : les membres arrivés plus tard peuvent aussi les
  lire. Avec le module E-mail, la case *Envoyer aussi par e-mail au groupe* (cochée par défaut)
  envoie un message, une nouvelle séance ou un sondage de dates, une modification, la date fixée
  par un sondage et une annulation à toutes les personnes du groupe qui ont une adresse, sauf
  l'auteur·e, avec l'adresse de l'auteur·e comme *Répondre à*. Décochez-la pour garder le message
  uniquement dans Zäme. L'auteur·e d'un message, ou le comité, peut le supprimer ; supprimer un
  groupe retire ses messages et séances de l'application (l'historique git les garde).
* Une **séance** a un titre, une date, une heure de début et de fin, un lieu et un ordre du jour.
  Les membres répondent *oui*, *non* ou *peut-être*, avec une remarque s'ils le souhaitent. **Toutes
  les personnes du groupe voient qui a répondu quoi, avec les remarques** : n'écrivez donc dans une
  remarque que ce que le groupe peut lire. Chaque personne du groupe peut imprimer la **liste de
  présence** (*Imprimer la liste de présence*) : nom, réponse et une colonne pour la signature,
  avec trois lignes vides pour les personnes venues sans s'annoncer. Chaque séance peut être ajoutée
  à une application de calendrier (fichier `.ics`) ; les invitations, modifications et annulations
  par e-mail contiennent aussi ce fichier.
* Un **sondage de dates** propose jusqu'à 20 dates. Chacun coche celles qui lui conviennent, la
  meilleure date est mise en évidence, et la ou le responsable la fixe d'un clic : le sondage
  devient une séance et le groupe est invité.
* Une séance peut être une **série** : *chaque semaine*, *toutes les deux semaines*, *chaque mois à
  la même date* ou *chaque mois le même jour de la semaine* (le deuxième mardi, le dernier
  vendredi) jusqu'à une date choisie, au plus 104 dates. Les dates sans séance (vacances, jours
  fériés) vont dans *N'a pas lieu le*. La page du groupe montre la prochaine date, l'abonnement au
  calendrier chaque date, et le fichier de calendrier à télécharger contient la série comme règle
  de répétition. Les réponses valent pour toute la série ; pour une date déplacée, planifiez une
  séance à part.

![Une séance](screenshots/fr/26-meeting.png "Une séance vue par un membre : détails, ajouter au calendrier, ma réponse, les réponses de tous.")

![Sondage de dates](screenshots/fr/27-poll.png "Un sondage de dates : chaque membre coche les dates qui lui conviennent ; la responsable fixe la date.")

**Dates** affiche les prochaines séances et les sondages ouverts de tous vos groupes. Vous y créez
votre **abonnement au calendrier** personnel : un lien privé auquel votre téléphone, Outlook ou
Thunderbird s'abonne. Il montre les séances de tous vos groupes (depuis trois mois en arrière ; les
sondages de dates une fois la date fixée), les **assemblées générales** auxquelles vous avez été
convoqué·e et les **événements** auxquels vous êtes inscrit·e, dans votre langue, et reste à jour.
Le lien n'est affiché **qu'une seule fois**, à sa création : copiez-le ou utilisez *S'abonner dans
le calendrier*, et traitez-le comme un mot de passe. *Créer un nouveau lien* désactive l'ancien ;
le lien cesse aussi de fonctionner quand votre accès est désactivé.

![Dates](screenshots/fr/28-dates.png "« Dates » : les prochaines séances de tous mes groupes et l'abonnement au calendrier personnel.")

Les groupes, messages et séances sont de simples fichiers YAML dans le répertoire de données
(`groups/<clé>/`), et chaque modification est un commit avec son auteur·e, comme tout dans Zäme.

## Événements

Avec le module **Événements** (il a besoin des *Groupes* et reste désactivé jusqu'à ce qu'un·e
administrateur·trice l'active), l'association publie ses événements : le concert annuel, une
répétition ouverte, un cours, la fête d'été. **Événements** dans la barre de menu (pour le comité sous *Association*) liste les événements à
venir pour chaque membre, aussi ceux réservés aux membres ; qui gère les événements voit aussi les
événements passés.

![Événements](screenshots/fr/40-events.png "« Événements » : les prochains événements avec les places libres, et le formulaire pour un nouvel événement.")

![Un événement](screenshots/fr/41-event.png "Un événement : inscriptions avec export CSV, votre propre inscription, le lien d'inscription publique, annuler ou supprimer l'événement.")

![Inscription publique](screenshots/fr/42-signup.png "La page d'inscription publique : les invités s'inscrivent sans login et acceptent la déclaration de protection des données.")

* Un événement a un titre, une date, un début et une fin, un lieu, une description et un nombre de
  **places** (comptées en personnes ; 0 signifie illimité). Avec la **liste d'attente**, les
  inscriptions au-delà des places attendent et obtiennent une place dans l'ordre d'arrivée dès que
  quelqu'un se désiste ou inscrit moins de personnes, ou que l'événement reçoit plus de places. Un
  **délai d'inscription** ferme la liste plus tôt que le début, si vous le souhaitez.
* Chaque événement est organisé par l'**association (comité)** ou par un **groupe** (*Organisé
  par*) ; le comité publie les événements de l'association, les **responsables d'un groupe** ceux
  des groupes qu'ils dirigent. Tous voient la **liste des inscriptions** (nom, e-mail, personnes,
  remarque, statut), suppriment une inscription et **exportent la liste en CSV** (pour la cuisine ou
  la caisse).
* La page de l'événement affiche le **lien d'inscription public** à placer sur le site web, un
  flyer ou un e-mail.
* **Annuler l'événement** garde l'événement et sa liste et peut envoyer l'annulation par e-mail à
  toutes les personnes inscrites ; **Supprimer l'événement** le retire avec toutes les inscriptions
  (git garde l'historique).
* Les **membres** s'inscrivent avec leur accès (nombre de personnes et remarque), modifient le
  nombre ou annulent leur inscription sur la page de l'événement. Une inscription vaut pour 1 à 10
  personnes ; un membre qui veut plus de places alors que d'autres sont sur la liste d'attente
  attend aussi son tour. Leurs inscriptions figurent dans leur abonnement au calendrier et dans leur
  export de données.
* Un événement **public** a en plus une page d'inscription **sans login** à `/signup/<événement>`
  (tous les événements publics : `/signup`) : les invités indiquent nom, e-mail et nombre de
  personnes et confirment la note sur la protection des données. Elle est protégée comme la
  demande d'adhésion en ligne : un champ caché que seuls les robots remplissent, un formulaire qui
  doit avoir quelques secondes, et au plus 10 inscriptions par adresse et par heure. Les membres y
  trouvent un lien pour s'inscrire plutôt avec leur accès.
* Avec l'**e-mail**, chaque inscription reçoit une confirmation (avec l'événement en fichier de
  calendrier) ou l'avis qu'elle est sur la liste d'attente ; l'obtention d'une place et l'annulation
  de l'événement sont aussi envoyées. Les e-mails aux invités contiennent un lien pour **annuler**
  eux-mêmes leur inscription.
* **Protection des données (LPD) :** les inscriptions des non-membres sont **supprimées
  automatiquement** un nombre de jours après l'événement (*Paramètres*, 30 par défaut). Le worker
  s'en charge ; l'événement ne garde que le nombre d'inscriptions, et le journal des événements
  consigne la suppression (sans noms). Les inscriptions des membres restent avec l'événement,
  comme leurs réponses aux séances.

## Carnets d'adresses

Avec le module **Carnets d'adresses** (il a besoin de *Groupes*), chaque groupe a un **carnet
d'adresses** à télécharger comme fichier vCard (`.vcf`, vCard 4.0) : ouvrez-le sur le téléphone,
dans Thunderbird ou Outlook, et les contacts du groupe y sont. **Carnets d'adresses** dans la barre
de menu (pour le comité sous *Association*) liste les carnets que vous pouvez télécharger ; la page d'un groupe renvoie au sien.

![Carnets d'adresses](screenshots/fr/43-address-books.png "« Carnets d'adresses » : un carnet vCard par groupe à télécharger, et qui voit vos propres coordonnées.")

![Calendriers et carnets d'adresses](screenshots/fr/44-dav.png "« Calendriers et carnets d'adresses » : la connexion à un serveur CalDAV/CardDAV ; le mot de passe est enregistré chiffré et n'est plus jamais affiché.")

* **Qui voit qui.** Le comité (tous ceux qui voient la liste des membres) reçoit tous les membres
  d'un groupe avec nom, e-mail, téléphone et adresse, ainsi qu'un carnet de tous les membres
  actuels. Les autres membres d'un groupe ne voient que ceux qui ont choisi de partager, et
  seulement ce qu'ils ont choisi.
* **Votre choix, sur la page *Carnets d'adresses*** (*Qui voit mes coordonnées ?*) : *seulement le
  comité* (par défaut), *mes groupes* (les groupes de travail dont vous faites partie, et le
  comité) ou *tous les membres* (aussi les groupes automatiques : tous les membres, catégories), et
  quelles informations : e-mail, téléphone, adresse. Quand vous partagez, l'e-mail et le téléphone
  sont cochés par défaut, l'adresse seulement si vous l'ajoutez ; au moins une information doit
  être cochée. Vous seul·e pouvez le changer, pas le comité. Chaque modification est un commit.
* Les carnets ne contiennent que le nécessaire : jamais la date de naissance, les notes, l'IBAN ni
  rien de financier. Un membre qui sort disparaît aussitôt de tous les carnets.
* Les fichiers sont produits à partir de la liste des membres et en lecture seule : les corrections
  se font dans Zäme, ainsi chaque modification garde son auteur·e.
* Un groupe peut avoir une **adresse de liste** (la partie avant le @, p. ex. `comite-fete`), que
  le comité saisit sur la page du groupe. Zäme n'y distribue pas lui-même de courrier : l'adresse
  est transmise au serveur de messagerie avec les membres du groupe.

**Calendriers et carnets d'adresses sur un serveur (CalDAV/CardDAV).** Au lieu de télécharger des
fichiers, les carnets d'adresses et les calendriers des groupes peuvent aller sur un **serveur
CalDAV et CardDAV** que votre association a déjà ou apprécie : Nextcloud, Radicale, Baïkal,
Stalwart, mailbox.org ou tout autre serveur standard. Les téléphones (iOS, Android avec DAVx⁵) et
les programmes de messagerie (Thunderbird, Outlook avec un plugin) les y récupèrent et restent à
jour. Un·e administrateur·trice le configure sous **Administration → Calendriers et carnets
d'adresses** (aussi accessible depuis la page *Carnets d'adresses*) :

* **Adresse du serveur** (le serveur ou votre compte sur celui-ci, p. ex.
  `https://cloud.example.ch/remote.php/dav` ; une adresse séparée pour les carnets d'adresses
  seulement si votre serveur en a une), **nom d'utilisateur** et **mot de passe**. Utilisez un
  **mot de passe d'application** valable seulement pour Zäme (dans Nextcloud : Paramètres →
  Sécurité) : votre mot de passe principal ne figure alors jamais dans Zäme, et vous pouvez
  révoquer l'accès sur le serveur à tout moment. Seules les adresses `https://` sont acceptées.
* Le mot de passe est **en écriture seule** : la page n'affiche que *défini le …*, jamais le mot de
  passe. Zäme l'enregistre chiffré, hors de git et des sauvegardes, et ne l'écrit jamais dans le
  journal des événements ni dans un message d'erreur. Enregistrer ou supprimer la connexion
  demande **votre propre mot de passe Zäme** (et le code de l'application d'authentification si la
  connexion à deux facteurs est activée). Laissez le champ du mot de passe vide pour garder celui
  qui est enregistré (même serveur et même utilisateur seulement). Si la clé du serveur a changé
  (après un déménagement), la page demande de saisir à nouveau le mot de passe.
* **Tester la connexion** s'exécute en arrière-plan : Zäme trouve lui-même vos calendriers et
  carnets d'adresses (la découverte standard) et les affiche. Choisissez ensuite **par groupe**
  un carnet d'adresses et un calendrier existants, **Créer** ou *ne pas synchroniser* ; avec
  *Créer un carnet d'adresses et un calendrier pour chaque groupe sans choix propre*, chaque groupe
  sans choix reçoit les siens. Chaque collection n'appartient qu'à un seul groupe (deux groupes
  dans un même carnet s'écraseraient mutuellement). Le carnet *Tous les membres (comité)* contient
  tout ; celui d'un groupe seulement les membres qui partagent leurs coordonnées avec le groupe
  (voir plus haut).
* Le **calendrier** d'un groupe contient ses séances depuis un an en arrière (les sondages de dates
  une fois la date fixée) ; le calendrier de *Tous les membres* contient aussi les assemblées
  générales auxquelles les membres ont été convoqués et les événements.
* **Dans un seul sens :** Zäme écrit et tient à jour ce qu'il écrit (peu après chaque modification
  et une fois par jour en entier). Ce qui est modifié ou supprimé sur le serveur est rétabli à la
  prochaine synchronisation ; les corrections se font dans Zäme. Zäme ne touche jamais aux
  entrées qu'il n'a pas écrites, et quand un membre sort, ses fiches disparaissent. La page
  indique par groupe combien d'entrées sont écrites et les éventuelles erreurs.
* Zäme écrit avec **un seul compte**. Qui peut voir les collections se règle sur le serveur avec
  ses partages : partagez *Tous les membres (comité)* uniquement avec le comité.
* *Synchronisation activée* suspend et reprend la synchronisation sans supprimer la connexion.
  **Supprimer la connexion** : Zäme arrête de synchroniser et oublie le mot de passe ; ce qu'il a
  écrit reste sur le serveur. La configuration et la suppression de la connexion figurent dans le
  journal des événements (le nom du serveur, jamais le mot de passe).
* **Hébergé :** si votre service d'hébergement fournit le serveur, la connexion est déjà
  configurée et affichée en lecture seule ; vous choisissez quand même les groupes.

**Pour les exploitants.** Les règles réseau sont les vôtres : seul le worker se connecte ;
uniquement https ; les serveurs d'un réseau privé ou sur la même machine (un Radicale sur le LAN)
demandent `dav.allow_private`, le http non chiffré `dav.allow_http` ; pas de redirection vers
d'autres serveurs. À la place de la page, `ZAEME_DAV__URL`, `ZAEME_DAV__USERNAME`,
`ZAEME_DAV__PASSWORD` ou l'appel d'hébergement `PUT /api/instance/dav` définissent la connexion
([HOSTING.md](HOSTING.md)). `provider.kind: files` écrit le même état (groupes, comptes, adresses
de liste, carnets d'adresses, calendriers) dans un dossier, pour un script de l'exploitant ; les
administrateur·trice·s voient la dernière synchronisation sur la page *Carnets d'adresses* et
peuvent en lancer une. Contexte : [ARCHITECTURE.md](ARCHITECTURE.md).

## Assemblée générale

![Assemblée générale](screenshots/fr/35-assembly.png "« Assemblée générale » : ordre du jour, présence, votes et élections selon l'art. 67 CC et procès-verbal approuvé conservé dans git.")

L'assemblée générale est l'organe suprême de l'association (art. 64 CC). Avec le module
**Assemblée générale**, le comité la prépare sous **Association → AG** :

* **Planifier** : titre, ordinaire ou extraordinaire, date et heure, lieu et remarques pour la
  convocation. Une nouvelle assemblée peut reprendre l'ordre du jour habituel d'une assemblée
  générale ordinaire (procès-verbal, rapport annuel, comptes et rapport des vérificateurs des
  comptes, décharge, budget et cotisations, élections, propositions, divers). Les points (jusqu'à
  40) sont *information*, *vote* ou *élection*, peuvent être déplacés vers le haut ou le bas et
  porter un texte, par exemple le libellé d'une proposition ou d'une modification des statuts ;
  chaque vote peut avoir sa propre majorité. Les membres ne voient une assemblée qu'une fois
  convoqués ; jusque-là, elle reste au comité.
* **Convoquer** : *Modèle de la convocation (PDF)* montre d'abord la lettre. Un clic convoque
  ensuite tous les membres actuels (actifs ou ayant annoncé leur démission : ils ont le droit de
  vote), par e-mail à toutes les personnes avec une adresse (avec le module E-mail, fichier de
  calendrier joint, dans la langue de chaque membre). La convocation n'est pas une circulaire : elle
  atteint aussi les membres qui ont coché *Pas de circulaires par e-mail*. Imprimez ensuite les
  *Lettres pour les membres sans e-mail* ou les *Lettres pour tous*, triées par NPA. Zäme vérifie le
  **délai de convocation** (20 jours, sauf autre indication dans les paramètres, de 0 à 180) et
  refuse une convocation tardive. Chaque convocation, aussi une convocation répétée, est conservée
  comme document à part, exactement telle qu'elle a été envoyée. Si la date, le lieu ou l'ordre du
  jour changent ensuite, Zäme vous demande de convoquer à nouveau.
* **Inscriptions** : les membres ouvrent l'assemblée, lisent l'ordre du jour et répondent *Je viens*
  ou *Excusé·e*, avec une remarque s'ils le souhaitent, jusqu'au jour de l'assemblée. Le comité
  voit les réponses et le nombre de personnes attendues. Une fois convoqués, les membres voient la
  prochaine assemblée sur leur **Aperçu** et dans leur **abonnement au calendrier** personnel ; une
  annulation y apparaît aussi.
* **Liste de présence** : après la convocation, *Liste de présence à signer (PDF)* imprime tous les
  membres avec droit de vote, numérotés, avec localité, réponse et une **colonne de signature**
  vide, et à la fin des lignes pour le nombre de présent·e·s et d'invité·e·s, à poser à l'entrée.
* **Présence** : le jour même, cochez les personnes présentes (les inscriptions sont préremplies)
  et comptez les invité·e·s sans droit de vote.
* **Décisions** : pour chaque vote et chaque élection, saisissez les oui, les non et les
  abstentions ; Zäme refuse plus de voix que de membres présents avec droit de vote et affiche le
  résultat que donne la règle de majorité : *majorité des membres présents* (par défaut, art. 67 CC :
  plus de la moitié des personnes présentes doivent dire oui, les abstentions comptent donc comme
  des non), *majorité des voix exprimées* (plus de oui que de non, les abstentions ne comptent pas)
  ou *deux tiers* (des oui et des non). Un autre résultat, par exemple une voix prépondérante,
  demande une remarque. Seuls les points figurant dans la convocation peuvent faire l'objet d'une
  décision (art. 67, al. 3, CC) ; un point renommé ensuite compte comme nouveau, et après un
  changement de date ou d'heure rien ne peut être saisi avant une nouvelle convocation. Jusqu'à
  l'approbation du procès-verbal, une décision peut être **modifiée ou supprimée** ; dès que des
  décisions sont saisies, la date ne peut plus changer.
* **Annuler l'assemblée** tant qu'aucune décision n'est saisie ; les membres convoqués reçoivent
  l'annulation par e-mail si vous le souhaitez. Une assemblée annulée reste dans la liste avec ses
  convocations.
* **Procès-verbal** : Zäme prépare un projet avec la présence et toutes les décisions ; complétez
  la présidence, la rédaction du procès-verbal et la discussion. Lors de l'approbation, saisissez la
  date à laquelle il a été approuvé (par le comité ou la prochaine assemblée, selon vos statuts).
  Dès que le procès-verbal est **approuvé**, l'assemblée est close et ne peut plus être modifiée.

Les membres voient les convocations, l'ordre du jour, les décisions et le procès-verbal approuvé
(aussi en PDF) ; le projet de procès-verbal reste au comité. Convocation et procès-verbal sont des
fichiers Markdown sous `documents/<année>/assembly/`, l'assemblée elle-même `assembly/<id>.yaml`,
chaque modification un commit.

## Notes de frais

![Notes de frais](screenshots/fr/36-expenses.png "« Notes de frais » : notes soumises et approuvées avec quittances, prêtes à exporter en fichier de paiement ISO 20022 pain.001.")

Avec le module **Frais**, chaque membre trouve **Frais** dans le menu : date, montant, objet et la
quittance (un PDF ou une photo prise avec le téléphone, réduite comme toute pièce justificative).
Les membres ne voient que leurs propres notes de frais, avec leur état (*soumise*, *approuvée*,
*payée*, *refusée* avec le motif, *retirée*). Pour le remboursement, le membre saisit son **IBAN**
sous *Mes données* ; Zäme le vérifie. Tant que la note de frais n'est pas traitée, le membre peut la
**retirer** (une faute de frappe, une quittance qui va ailleurs) ; rien n'est comptabilisé, la note
garde son numéro et reste classée comme *retirée*.

Chaque nouvelle note de frais apparaît sur l'**aperçu** du caissier ou de la caissière dans la carte
*Notes de frais en cours* (celles à vérifier, avec un lien, et celles approuvées qui restent à
rembourser). Avec le module E-mail, les caissier·ère·s reçoivent en plus un court **e-mail** avec le
lien vers la note (dans leur propre langue ; si aucun accès avec le rôle caissier·ère n'a d'adresse
e-mail, il part à l'adresse de l'association).

Le caissier ou la caissière ouvre *Comptabilité → Frais* (le comité et les vérificateur·trice·s des
comptes peuvent consulter) :

* **Approuver** : choisir le compte de charges, la date de l'écriture et, s'il existe des projets,
  le projet. Zäme comptabilise *charge à dettes envers le membre*
  (`Liabilities:2000-…:<n° de membre>`), avec la quittance comme pièce justificative. Jusqu'au
  remboursement, le montant figure comme dette au bilan.
* **Refuser** avec un motif, que le membre voit. Rien n'est comptabilisé ; la quittance reste
  classée.
* **Fichier de paiement** : un clic télécharge un fichier **pain.001** (ISO 20022, Swiss Payment
  Standards) avec toutes les notes de frais approuvées et non payées dont le membre a un IBAN,
  débitées du compte de l'association (pas du QR-IBAN). Téléversez-le dans l'e-banking et validez
  les paiements là-bas ; Zäme ne paie rien lui-même. Le fichier demande à la banque une écriture
  par note de frais, afin que chaque paiement figure séparément dans le relevé. Vous choisissez
  l'**IBAN à débiter** (proposés : l'IBAN de l'association et ceux que l'import bancaire a
  mémorisés ; un QR-IBAN est refusé, car il ne peut que recevoir) et la **date d'exécution** (ce
  jour ou plus tard). Les notes approuvées dont le membre n'a pas d'IBAN sont listées et laissées
  hors du fichier. Le fichier nécessite l'adresse de l'association et un code de pays à deux lettres
  (CH) dans les *Paramètres*, et fonctionne en CHF ou en EUR.
* **Comptabiliser les remboursements** dès que la banque les a exécutés : avec le module Import
  bancaire, importez simplement le relevé ; Zäme reconnaît chaque paiement au numéro de la note
  (ou au montant et à l'IBAN) et le comptabilise. Ou à la main : cocher les notes de frais, choisir
  le compte bancaire et la date. Une écriture par note de frais ; elle est alors *payée*.

Comme pour les factures, l'état découle des écritures : extourner le remboursement rend la note de
frais à nouveau ouverte. Extourner l'approbation l'annule, mais seulement tant qu'elle n'est pas
payée : pour une note déjà remboursée, extournez d'abord le remboursement. Le caissier ou la
caissière peut approuver et rembourser ses propres frais (souvent, une seule personne tient la
caisse) ; pour les vérificateur·trice·s des comptes, la note de frais est alors marquée
*auto-approuvée* ou *auto-remboursée* dans la liste et sur la note. Le caissier ou la caissière
peut aussi saisir une note de frais pour un membre. Les notes de frais sont enregistrées sous
`expenses/<numéro>.yaml`, les quittances sous `documents/<année>/expenses/`.

### Décompter du travail, personnes externes

Sous *Frais*, on choisit ce que l'on décompte : des **frais** (argent avancé, avec quittance) ou du
**travail** : la date, quel travail, les **heures** et un **tarif horaire** (le montant est alors
heures × tarif) ou directement un montant. On peut joindre sa propre facture (PDF ou photo) ; sans
elle, Zäme établit à partir des indications un **rapport de travail** en PDF, qui est la pièce
justificative de l'écriture (art. 957a CO). Le décompte suit le même chemin que les frais :
approbation (compte de charges au choix, p. ex. honoraires), fichier de paiement, versement.
L'écriture et le virement indiquent *travail* au lieu de *frais*.

La personne qui décompte indique si elle exerce une **activité indépendante** (affiliée à l'AVS).
Sinon, Zäme affiche une remarque au caissier ou à la caissière avant l'approbation : le paiement
est alors un salaire. Jusqu'à CHF 2'500 par année, les cotisations AVS ne sont décomptées qu'à la
demande de la personne ; au-delà, il relève de la comptabilité salariale (module *Engagements et
salaires*). La limite ne s'applique pas aux associations qui ont des productions de danse ou de
théâtre, un orchestre ou une école dans le domaine artistique. À côté de la remarque figure ce que
la personne a déjà décompté comme travail dans la même année.

**Personnes externes.** Une personne qui travaille pour l'association, lui a prêté de l'argent ou
en reçoit autrement sans être membre est saisie par le comité comme fiche de membre avec le statut
**Externe (non membre)** et reçoit un login comme tout membre. Les personnes externes voient *Mes
données* (avec l'IBAN pour le versement) et *Frais*, et y décomptent frais et travail. Elles ne
comptent pas comme membres : pas de facture de cotisation, pas d'assemblée générale (ni
convocation, ni ordre du jour, ni procès-verbal), pas de documents pour les membres (seulement les
statuts en vigueur), pas de circulaires (sauf avec le filtre *Externe*), ni dans les groupes
automatiques *Tous les membres* et des catégories. La liste des membres les montre avec le filtre
*Externe* ou *Tous*. Le comité peut les ajouter à d'autres groupes, et une personne externe avec le
rôle comité (un membre du comité qui n'est pas membre de l'association) fait partie du groupe
*Comité*. Quand la collaboration prend fin, le comité inscrit la **date de sortie** ; le délai de
conservation court dès lors comme pour les anciens membres.

## Dons

![Dons](screenshots/fr/37-donations.png "« Dons » : totaux annuels par donateur·trice (membres et externes), formulaire de saisie et attestations de dons en PDF.")

Avec le module **Dons**, *Comptabilité → Dons* montre les dons d'une année civile (l'année fiscale)
par donateur·trice, et chaque don séparément.

* **Comptabiliser un don** : choisir le donateur ou la donatrice, la date, le montant, le compte sur
  lequel l'argent est arrivé et le compte de produits (proposé : *3100 Dons et contributions de
  soutien*), au besoin avec un texte et un projet. Chaque don est une écriture ordinaire marquée
  comme don ; un don erroné s'extourne depuis sa pièce et ne compte alors plus.
* Les **donateur·trice·s** sont des membres ou des **donateur·trice·s externes** : personnes ou
  organisations qui ne sont pas membres, enregistrées sous *Donateur·trice·s* avec nom et adresse
  (`donors/D0001.yaml`). Ces données sont visibles pour qui peut voir la liste des membres (comité,
  caissier·ère, administrateur·trice), pas pour les vérificateur·trice·s des comptes ni pour les
  membres ; les vérificateur·trice·s voient les dons avec noms et montants et peuvent imprimer les attestations établies (comme pièces, à l'instar des factures). Une fois le délai de
  conservation des paramètres écoulé depuis le dernier don, les données d'un donateur externe
  peuvent être supprimées ; les écritures gardent le nom, comme la comptabilité l'exige.
* **Attestation de dons** : une lettre PDF par donateur·trice et par année avec tous les dons, le
  total, la mention qu'ils ont été faits sans contrepartie et le **texte sur l'exonération
  fiscale** des paramètres, signée par la personne qui y est indiquée. Sans ce texte, la lettre
  n'est qu'un remerciement : les dons ne sont déductibles qu'envers une association exonérée par
  l'administration fiscale cantonale.
* **Établir** : une attestation va à l'administration fiscale, son numéro désigne donc toujours la
  même lettre. *Établir les attestations* donne à chaque donateur·trice de l'année qui n'en a pas
  (ou dont l'attestation est dépassée) une attestation numérotée (`2026-D0001`), à la date que
  vous choisissez ; un montant minimal écarte les petits dons (beaucoup de cantons n'admettent la
  déduction qu'à partir de CHF 100 par année). Le worker enregistre ensuite chaque PDF **une seule
  fois** comme pièce sous `documents/<année>/donations/`, et une nouvelle impression donne toujours
  ce fichier. Tant qu'une attestation n'est pas établie, son lien donne un **projet**, marqué comme
  tel et sans numéro. Un·e donateur·trice seul·e s'établit depuis sa ligne ou sa page.
* **Corrections** : un don extourné ou ajouté après l'établissement rend l'attestation
  **dépassée** (elle s'imprime toujours telle qu'elle est partie). *Établir à nouveau* donne un
  nouveau numéro (`2026-D0001-2`) qui **remplace** l'ancien ; les deux restent dans la liste des
  attestations établies avec leur état (valable, dépassée, remplacée par …, retirée), chacune avec
  son PDF. Si tous les dons de l'année ont été extournés, établir à nouveau **retire**
  l'attestation : elle est marquée comme retirée (le PDF archivé reste tel qu'il est parti), son
  lien ne la propose plus et vous en informez la personne. La page de la personne donatrice montre
  une telle année comme *toutes extournées*, avec son propre bouton **Retirer**. Une attestation qui reste dépassée parce
  que le nouveau total est inférieur au montant minimal est signalée dans le message, sans être
  retirée.
* **Impression groupée** : après l'établissement, *Ouvrir les attestations établies* les réunit
  dans un PDF avec page de garde, triées par NPA ; *Imprimer toutes les attestations établies*
  donne toutes les attestations valables de l'année (établissez d'abord à nouveau les dépassées).
* Les membres qui ont fait un don trouvent leurs **propres attestations** sous *Mes données*
  (l'attestation établie, sinon un projet) ; la page du membre renvoie à ses dons. Les dons et les
  attestations établies font partie de l'export des données personnelles du membre.

### Soutiens

Sous *Dons → Soutiens*, le caissier ou la caissière définit des **niveaux** : clé, libellé, montant
minimal, période en mois (12 par défaut) et au besoin un **projet**. Un niveau est atteint par qui a
donné au moins le montant pendant la période ; avec un projet, seuls les dons sur ce projet
comptent, par exemple pour un groupe de travail. Zäme calcule le niveau à partir des écritures de
dons (un don extourné ne compte pas) et montre qui a quel niveau et **jusqu'à quand** il vaut sans
nouveau don. Le niveau figure aussi sur la page du donateur ou de la donatrice.

D'autres systèmes de l'association lisent la même liste avec un **jeton d'API** (domaine *lire la
comptabilité*, module *Jetons d'API*) : `GET /api/donations/supporters` donne par donateur·trice le
nom, l'organisation, le niveau, le montant compté et le dernier jour où il vaut ; l'adresse e-mail
seulement si le jeton peut aussi *voir la liste des membres* (comme les adresses des donateur·trice·s). Le site ou la
plateforme d'un groupe de travail peut ainsi accorder à une organisation qui a donné le statut de
*soutien* et ce qui va avec. Zäme lui-même n'envoie rien à l'extérieur.

## TWINT

Avec le module **TWINT**, Zäme affiche les codes TWINT de l'association là où l'on paie et
comptabilise ce qui arrive par eux. Zäme ne crée pas de codes TWINT lui-même : TWINT n'a pas
d'interface publique pour cela. L'association crée gratuitement le **code QR (sticker)** ou le
**lien de paiement** dans le portail TWINT ou avec l'offre TWINT pour les associations (elle paie
une commission par paiement, environ 1,3 %), de préférence **un par usage** : vente de gâteaux,
fête d'été, dons, un groupe de travail.

* **Saisir un code** (*Comptabilité → TWINT*) : nom, lien de paiement (Zäme en dessine le code QR)
  ou l'image ou le PDF de TWINT, au besoin un **groupe** ou un **événement**, le **compte de
  produits** (proposé : produits des manifestations pour un événement, sinon dons) et un
  **projet**. Le caissier ou la caissière fixe le compte et le projet.
* **Groupes et événements** : la direction d'un groupe et qui organise un événement ajoutent
  elles-mêmes un code sur sa page (sans choisir compte ni projet). Les membres du groupe le voient
  là ; un événement le montre à tous les logins et, s'il est public, sur la page d'inscription
  publique.
* **Affiche** : *À imprimer (PDF)* donne une page A4 avec le nom de l'association, le nom du code
  et un grand code QR pour le stand ou la caisse. Sur un téléphone, *Payer avec TWINT* ouvre
  directement l'app.
* **Comptabiliser un versement** (*Versements TWINT*) : TWINT verse chaque semaine (ou chaque
  jour) un montant global, commissions déjà déduites ; la répartition figure dans le décompte du
  portail TWINT. Le caissier ou la caissière saisit par code le **montant brut** et la
  **commission** et téléverse le décompte comme pièce justificative. Zäme comptabilise par code
  *1090 TWINT (compte de transit) et 6900 charges financières à compte de produits*, avec le
  projet du code ; le compte de transit est ouvert la première fois. L'**import bancaire** propose
  le même compte de transit pour le crédit de TWINT ; il revient alors à zéro (*Pas encore à la
  banque* montre le reste).
* Un code qui ne sert plus est **archivé**, pas supprimé : ses écritures y renvoient. Les codes
  sont enregistrés sous `twint/<numéro>.yaml`, leurs images sous `twint/images/`, les décomptes
  sous `documents/<année>/twint/`.

## Engagements et salaires

![Engagements et salaires](screenshots/fr/45-employment.png "« Engagements et salaires » : les engagements, les brouillons et paiements en cours, et les délais pour la déclaration des salaires et les certificats de salaire.")

![Un décompte de salaire](screenshots/fr/46-payslip.png "Un décompte de salaire : salaire brut, déductions AVS/AI/APG et AC, salaire net, cotisations de l'association, et correction d'un décompte payé.")

![L'année salariale](screenshots/fr/47-employment-year.png "L'année : les chiffres par personne pour la déclaration des salaires à la caisse de compensation (PDF, CSV) et les certificats de salaire.")

Beaucoup d'associations paient quelques personnes un peu : la directrice, un entraîneur, la personne
qui nettoie le local. Avec le module **Engagements et salaires** (désactivé tant qu'un·e
administrateur·trice ne l'active pas, aussi dans les anciens répertoires de données), le·la
caissier·ère tient ces salaires dans Zäme, avec les règles suisses qui se trompent le plus souvent
dans les tableurs. Menu **Finances → Salaires** (caissier·ère, vérificateur·trice·s des comptes,
administrateur·trice ; le reste du comité ne voit que les écritures du journal, avec nom et total) :

* **Les pages** : *Salaires* a quatre onglets : **Engagements** (la liste, *Saisir un
  engagement*), **Traitement et versement des salaires**, **Année, déclaration des salaires,
  certificats de salaire** et **Paramètres et taux**. L'aperçu montre aussi les projets ouverts, les
  décomptes comptabilisés mais pas encore versés (avec leur total) et les **échéances** : la
  déclaration des salaires à la caisse de compensation d'ici au 30 janvier, les certificats de
  salaire aux employé·e·s d'ici au 31 janvier. Un nouvel employeur s'annonce auprès d'une caisse de
  compensation dans les 30 jours qui suivent le premier engagement.
* **Est-ce un engagement ?** Avant un nouvel engagement, trois questions : seuls des frais effectifs
  ou des frais forfaitaires dans les limites usuelles sont des frais (note de frais ou écriture
  ordinaire) ; une musicienne indépendante engagée pour un concert envoie une facture ; tout le reste
  payé pour le travail est un salaire AVS, même s'il s'appelle « indemnité » ou « honoraires ».
* **Paramètres et taux → L'association comme employeur** (caissier·ère, administrateur·trice) : le
  type d'association (**culture**, **sport** ou autre : il détermine les règles des salaires de
  minime importance et de la LAA dans le sport), la procédure (**ordinaire** ou **simplifiée**), la
  caisse de compensation et votre numéro d'affilié·e, le canton, la caisse d'allocations
  familiales, l'assureur-accidents et la police, la caisse de pension (vide : personne n'est soumis à
  la LPP), qui signe le certificat de salaire (champ I), le règlement des frais (champ 15), le
  **compte des salaires** (5000 par défaut) et si **l'association prend en charge la prime ANP**
  (sinon elle est déduite du salaire).
* **Taux par année** (`employment/rates/<année>.yaml`, sur la même page) : ils partent des valeurs
  fournies, chacune avec sa source (mémentos 2.01, 2.04, 2.07, montants du Conseil fédéral pour
  2027) ; le·la caissier·ère saisit ce que fixent la caisse de compensation et l'assureur-accidents
  (CAF, frais d'administration, AP, ANP). Pour une année sans valeurs fournies, celles de l'année
  précédente s'appliquent, avec un avertissement de les vérifier. *Rétablir les valeurs par défaut*
  reprend les valeurs fournies, mais garde celles de la caisse et de l'assureur. Un décompte
  comptabilisé garde les taux qu'il a utilisés.
* **Engagements** de membres ou de personnes externes (`employment/people/P0001.yaml`, avec nom,
  adresse, date de naissance et IBAN) : fonction, début et fin, salaire par mois, par heure (avec
  une indemnité de vacances facultative sur sa propre ligne), par intervention ou en forfait annuel,
  heures par semaine, numéro AVS, IBAN pour le salaire (repris de la personne s'il est vide),
  montants LPP de la caisse de pension, un projet. Autres champs : les **heures ou interventions
  attendues par année** (avec le taux, elles donnent le salaire annuel attendu, qui détermine les
  règles des salaires de minime importance et de la LPP), le jour où l'**âge de référence** est
  atteint s'il ne s'agit pas du 65e anniversaire (femmes des années de transition AVS 21), *Renonce
  à la franchise dès l'âge de référence*, *Soumis·e à l'impôt à la source (procédure ordinaire)*,
  les cases **F** (transport gratuit) et **G** (cantine) du certificat de salaire, *Informé·e par
  écrit le* (art. 330b CO) et une note interne. Le numéro AVS et l'IBAN du salaire figurent dans
  l'engagement, pas dans la fiche du membre que lit le comité ; la personne d'un engagement ne
  change jamais. Quand la fonction, le salaire, les heures, le début ou la fin changent, Zäme vous
  rappelle de communiquer les nouvelles conditions par écrit à la personne et d'en saisir la date.
  Les **heures et interventions** se saisissent par engagement et par jour.
* **Traitement des salaires** (*Traitement et versement des salaires*) : choisissez le mois et la
  date de paiement (vide : le dernier jour du mois) ; *Créer les projets* crée un projet par
  engagement en cours : le salaire mensuel, les heures ou interventions du mois, un forfait annuel
  en décembre ou dans le mois où l'engagement se termine. Un engagement qui a déjà un décompte pour
  ce mois, ou aucune heure ni intervention, est omis et nommé. Un décompte isolé se crée sur la page
  de l'engagement (*Créer un décompte de salaire*). Chaque projet montre son calcul et ses
  avertissements et se modifie ligne par ligne (période, date de paiement, salaire, indemnité de
  vacances, jetons de présence, prestations non périodiques, autres prestations, frais, impôt à la
  source), puis *Enregistrer et recalculer* ; *PDF (projet)* l'affiche, *Abandonner* le supprime.
  Comptabilisez les projets un par un (*Enregistrer et comptabiliser*) ou ensemble (*Comptabiliser
  la sélection* ; un projet qui ne peut pas être comptabilisé n'est pas coché). Un décompte reçoit
  le numéro suivant (`L2026-0001`) seulement lors de sa comptabilisation : les numéros n'ont donc
  pas de lacunes. La période peut se situer dans l'année précédente (décembre payé en janvier) : le
  décompte compte pour l'année du versement, avec une remarque de vérifier auprès de la caisse de
  compensation.
* **Le calcul** suit les règles pour les associations, chaque montant arrondi à 5 centimes :
  AVS/AI/APG et AC (AC jusqu'au salaire maximal), dès le 1er janvier qui suit le 17e anniversaire ;
  dès le mois qui suit l'âge de référence (le 65e anniversaire, ou la date saisie dans l'engagement)
  pas d'AC et la franchise de CHF 1'400 par mois, comptée depuis le début de l'année (sauf
  renonciation) ; les **salaires de minime importance** jusqu'à CHF 2'500 par an sans cotisations,
  sauf si la personne les demande ou si plus est attendu, et le décompte qui fait dépasser la limite
  rend toute l'année soumise et rattrape les cotisations précédentes (une case du projet permet à
  **l'association de prendre en charge la part de la personne au rattrapage**) ; jamais pour les
  **associations culturelles** (chœurs, orchestres, théâtre, danse, musées) : cotisations dès le
  premier franc ; ANP dès 8 heures par semaine ; CAF, frais d'administration et AP à charge de
  l'employeur ; LPP en montants fixes ; 5 % d'impôt à la source dans la **procédure simplifiée**.
  Sur un salaire de minime importance, aucune prime LAA n'est prélevée ; la personne est assurée
  quand même.
* **Cotisations sur un salaire de minime importance** : la demande de la personne est notée sur la
  page de l'engagement avec sa date (une demande informelle suffit) ; les cotisations sont prélevées
  à partir de ce jour, pas rétroactivement, et la saisie ne peut pas être annulée.
* **Avertissements** sur chaque projet et chaque décompte (et dans la liste des projets du
  traitement des salaires) : année au-dessus de CHF 2'500, seuil d'entrée LPP, limites de la
  procédure simplifiée, limite LAA dans le sport, droit possible aux allocations familiales, impôt à
  la source ordinaire, pas d'IBAN pour le versement, un **versement négatif** (la personne doit le
  montant à l'association : comptabilisez le remboursement comme paiement), une période dans l'année
  précédente, des indications pour les moins de 18 ans, après l'âge de référence et dans les
  associations culturelles, les informations selon l'art. 330b CO non données dans le mois.
  L'aperçu et la page d'accueil montrent les avertissements généraux : pas d'assureur-accidents,
  association culturelle, taux manquants (comptés comme 0) ou repris de l'année précédente, date de
  naissance ou numéro AVS manquant. Une **date de naissance manquante bloque** la comptabilisation :
  les règles liées à l'âge en ont besoin.
* **Écritures** : une écriture par décompte (*salaire, charges sociales / assurances sociales,
  assurance-accidents, caisse de pension, impôt à la source et ce qui est dû à la personne*,
  `Liabilities:2000-…:<personne>`) ; les comptes 5700, 5800, 2270, 2271, 2272 et 2279 sont ouverts à
  la première utilisation. Les écritures n'ont pas de pièce jointe : le journal ne montre jamais le
  détail. Quand vous payez une facture de la caisse de compensation (AVS/AI/APG, AC, CAF), de
  l'assureur-accidents, de la caisse de pension ou de l'impôt à la source, comptabilisez-la sous
  *Traitement et versement des salaires → Facture de la caisse de compensation ou de l'assurance
  payée* (montant, compte de trésorerie, date et un texte comme *Acompte T1*) ; elle diminue la
  dette correspondante.
* **Versement** comme pour les notes de frais : un fichier **pain.001** avec chaque décompte
  comptabilisé non payé (le numéro du décompte est la référence de bout en bout) ; les décomptes
  sans IBAN sont listés à part et laissés hors du fichier, et la date d'exécution ne peut pas se
  situer dans le passé. L'**import bancaire** reconnaît les versements à ce numéro ou au montant et à
  l'IBAN ; ou comptabilisez-les à la main, aussi un par un sur la page du décompte (*Comptabiliser le
  versement*).
* **Corrections** : un décompte comptabilisé n'est jamais modifié. Pas encore versé : *Corriger*
  extourne l'écriture et ouvre un nouveau projet. Déjà versé : un décompte de correction avec les
  anciennes lignes en négatif et les bonnes ; la différence est versée (l'écriture d'un décompte
  versé ne peut pas être extournée dans le journal tant que son versement n'est pas extourné). Une
  correction rend les cotisations sur le montant retiré (AVS, AC et LAA seulement jusqu'à ce que
  l'année doit encore, plafonds compris) et ne comptabilise plus de LPP : les montants mensuels de la
  caisse de pension ont été comptabilisés avec le décompte. Une année de nouveau égale ou inférieure
  à CHF 2'500 après des cotisations reste soumise à cotisations, avec l'avertissement que la caisse
  de compensation décide.
* **Décompte de salaire en PDF** dans la langue de la personne (le décompte écrit de l'art. 323b CO),
  archivé une fois par le worker sous `documents/<année>/employment/` comme pièce.
* **L'année** : un aperçu par personne, la **déclaration des salaires AVS** (PDF et CSV, dans
  l'ordre demandé par les caisses de compensation ; salaires de minime importance à part) avec
  *Noter comme remise*, et les données de chaque **certificat de salaire** (formulaire 11) dans
  l'ordre officiel des champs, à reporter sur le formulaire ou dans le certificat remplissable de
  l'AFC. Les données existent aussi en PDF par engagement et par année (dans la langue de la
  personne, aussi depuis la page de l'engagement). Une personne avec plusieurs engagements reçoit
  une feuille par engagement, marquée *Un des n certificats de salaire* ; le règlement des frais va
  dans le champ 15 ; dans les cantons BS, BE, FR, JU, NE, SO, VD et VS, la feuille rappelle que le
  canton demande une copie. La feuille n'est pas le certificat lui-même.
* **Les employé·e·s avec un accès** trouvent leurs décomptes et les données de leur certificat de
  salaire sous *Mes données*, et le dernier décompte sur l'aperçu (*Mon salaire*). Le·la
  caissier·ère, les vérificateur·trice·s des comptes et l'administrateur·trice y voient une carte
  **Salaires** avec les principaux avertissements, les projets et les salaires pas encore versés.
  Les personnes externes n'ont pas d'accès : elles reçoivent le papier ou le PDF.
* **Protection des données et conservation** : aucun jeton API ne lit les données salariales.
  L'export d'un membre (art. 25 LPD) contient ses engagements, décomptes et saisies, même module
  désactivé. Les données d'une personne externe forment un fichier JSON que le·la caissier·ère ne
  peut récupérer qu'à l'adresse `/api/employment/people/P0001/export` ; l'application n'a pas
  de bouton pour cela, et les données d'une personne externe ne peuvent pas être
  modifiées ni supprimées dans l'application. Les données salariales sont conservées jusqu'au
  31 décembre de la dixième année qui suit le dernier décompte (art. 958f CO) : jusque-là, et tant
  qu'un engagement est en cours, la personne ne peut pas être supprimée. Les écritures restent dans
  tous les cas. Qui a le droit *Données & sauvegarde* télécharge tout le répertoire de données,
  salaires compris.

Pas dans le module : transmission ELM/Swissdec, impôt à la source ordinaire selon les barèmes
cantonaux (seulement une ligne manuelle avec avertissement), calcul LPP, indemnités journalières
maladie et versement des allocations familiales, la mise en page officielle du formulaire 11.
Au-delà de quelques employé·e·s, un logiciel de salaires ou une fiduciaire est le meilleur choix.

## Documents

Avec le module **Documents**, l'association garde ses statuts, règlements, procès-verbaux, rapports
annuels et autres documents au même endroit (*Documents* dans la barre de menu, pour le comité sous *Association*). Chaque document a un numéro
(`DOK0001`), un titre, un type (statuts, règlement, procès-verbal, rapport annuel, autres), une date
(adoption, séance) et une visibilité : **comité seulement** ou **tous les membres**.

![Documents](screenshots/fr/39-documents.png "« Documents » : statuts, règlements et procès-verbaux avec leurs versions, pour le comité ou pour tous les membres.")

* **Classer** : le comité téléverse un document avec son premier fichier et une remarque
  facultative comme *adopté par l'AG*. Sont acceptés PDF, ODT/ODS/ODP, DOCX/XLSX/PPTX, DOC/XLS,
  TXT, Markdown, PNG et JPG, jusqu'à 15 Mo. Les PDF, les images et les fichiers TXT s'ouvrent dans le
  navigateur, les autres sont téléchargés.
* La liste se recherche par titre ou nom de fichier et se filtre par type et selon qu'un document
  est archivé ou non. Le comité peut modifier plus tard le titre, le type, la date et la
  **visibilité** d'un document sur sa page (par exemple pour montrer à tous les membres un
  procès-verbal approuvé).
* Les **nouvelles versions** gardent les anciennes : sur la page du document, *Téléverser une
  nouvelle version* (avec une nouvelle date, par exemple pour des statuts révisés). Chaque version
  reste dans la liste avec sa date, son fichier, qui l'a téléversée et quand, et peut toujours être
  ouverte ; chaque téléversement est aussi un commit dans le répertoire de données (le comité les
  voit comme historique des modifications sur la page).
* Les **membres** voient les documents destinés à tous les membres, avec leurs versions
  précédentes. Les documents du comité ne sont visibles que par le comité et les
  administrateur·trice·s (droit *Classer les documents de l'association et lire ceux du comité*) ;
  pour les autres, ils n'existent pas.
* **Archiver** au lieu de supprimer : un règlement qui n'est plus en vigueur est archivé. Il garde
  ses versions et son historique et peut être repris ; d'ici là, il ne reçoit pas de nouvelle
  version.
* **Statuts en vigueur** : les statuts les plus récents destinés à tous les membres et non archivés.
  Sous **Paramètres → Statuts & droit**, le lien vers les statuts peut y renvoyer au lieu d'une
  adresse web ; le formulaire public d'inscription en ligne y renvoie alors aussi, et une demande
  garde le lien vers la version que la personne a acceptée. Tant que les paramètres y renvoient,
  leur adresse fonctionne sans connexion : elle peut donc aussi figurer sur le site web de
  l'association.
* Les fichiers font partie du répertoire de données, et donc de chaque sauvegarde et de chaque
  `git clone`.
* **Assemblées générales** : si le module Assemblée générale est activé, la page liste aussi chaque
  convocation telle qu'elle a été envoyée et les procès-verbaux (classés sous
  `documents/<année>/assembly/`), en lecture seule : les membres voient les convocations et les
  procès-verbaux approuvés, le comité aussi les procès-verbaux en projet. On les modifie sur la page
  de l'assemblée.
* Les documents destinés à tous les membres figurent aussi sous **Mes données**, les plus récents
  sur la page d'accueil.

## Jetons API

Avec le module **Jetons API** (désactivé par défaut), un autre programme lit des données de Zäme
sans mot de passe : un tableur qui récupère la liste des membres, un script qui exporte le
journal, le site web de l'association qui affiche le nombre de membres. Le comité, le·la
caissier·ère et les administrateur·trice·s trouvent **Jetons API** sous **Administration**.

![Jetons API](screenshots/fr/48-tokens.png "« Jetons API » : accès en lecture seule pour un autre programme, limité aux domaines choisis et jusqu'à une date d'expiration.")

* **Créer** : un nom (*liste des membres pour le site web*), ce que le jeton peut lire (*Voir la
  liste des membres*, *Consulter la comptabilité et les rapports* : uniquement des droits de
  lecture que votre accès a lui-même) et une date d'expiration (90 jours proposés, 366 au
  maximum). Le jeton est affiché **une seule fois**, avec un exemple de requête ; Zäme n'en garde
  qu'une empreinte (hachage SHA-256), dans `.zaeme/tokens.json` sur le serveur, jamais dans git ni
  dans une sauvegarde.
* **Utiliser** : le programme envoie `Authorization: Bearer <jeton>` à chaque requête, p. ex.
  `curl -H "Authorization: Bearer zaeme_…" https://verein.example.ch/api/members`. Un jeton ne
  répond **qu'aux requêtes GET**, et seulement sur les pages de ses droits (liste des membres et
  export CSV, journal, rapports, liste des factures …). Avec *Consulter la comptabilité et les
  rapports*, il lit aussi une facture et son PDF ; avec *Voir la liste des membres*, les documents
  destinés à tous les membres, les assemblées générales que voient les membres et les groupes de
  l'accès qui l'a créé. Un jeton n'y a jamais les droits de gestion du comité : pas de documents du
  comité, pas d'assemblée en préparation, pas de groupe dont l'accès ne fait pas partie. Toute
  modification (POST, PUT, DELETE) avec un jeton est refusée (`403`), de même que vos propres
  données, la page d'accueil et l'export des données personnelles.
* **Jamais plus que l'accès** : un jeton lit avec les droits de son domaine que l'accès qui l'a
  créé a *encore aujourd'hui*. Il **prend fin définitivement** (`401`, *terminé* dans la liste)
  quand le mot de passe de cet accès change (aussi avec un lien de réinitialisation), quand la
  connexion à deux facteurs est activée, désactivée ou réinitialisée, ou quand l'accès perd le rôle
  qui permet de créer des jetons. Les jetons d'un accès désactivé ou supprimé répondent aussi `401`
  (*Accès inactif* dans la liste), de même que les jetons expirés ou révoqués. Un programme qui
  envoie sans cesse des jetons erronés est bloqué pendant 15 minutes (`429`). Les jetons expirés ou
  terminés restent dans la liste jusqu'à leur révocation, mais ne comptent plus dans le maximum de
  20 jetons par accès.
* **La liste** montre chaque jeton avec ce qu'il peut lire, sa date d'expiration et sa **dernière
  utilisation**. *Révoquer* y met fin immédiatement. Les administrateur·trice·s voient et révoquent
  les jetons de tous les accès (p. ex. quand quelqu'un quitte le comité).
* **Traçable** : la création et la révocation figurent dans le journal des événements de
  l'association (`token-created`, `token-revoked`, avec le numéro et le nom du jeton, jamais le
  jeton lui-même) et sont des commits dans le dépôt de données. L'export des données personnelles
  liste vos jetons avec leur dernière utilisation.
* Désactiver le module arrête tous les jetons ; ils refonctionnent après la réactivation. Après la
  restauration d'une sauvegarde sur un autre serveur, les jetons ont disparu et doivent être créés
  à nouveau.

## Comptes annuels et clôture

![Comptes annuels](screenshots/fr/13-annual-accounts.png "Comptes annuels : compte de résultat et bilan avec les chiffres de l'exercice précédent, et lignes de signature pour la caisse et la vérification.")

Les **comptes annuels** montrent, pour chaque exercice :

* le **compte de résultat** avec comparaison à l'exercice précédent,
* le **bilan** avec comparaison à l'exercice précédent et le résultat de l'exercice,
* le **résultat par projet**, dès qu'il existe des projets (voir [Projets](#projets-centres-de-couts)),
* des lignes de signature pour la caisse et la vérification des comptes.

Avec **Imprimer / PDF**, ils partent chez les vérificateurs et à l'assemblée générale. Pour un
exercice en cours, le rapport est marqué *provisoire*.

### Budget

![Budget](screenshots/fr/29-budget.png "« Budget » : produits et charges prévus par compte à côté du budget et des chiffres effectifs de l'exercice précédent.")

Avec le module **Budget**, *Comptabilité → Budget* (aussi accessible depuis les comptes annuels)
montre le budget d'un exercice par compte de produits et de charges, à côté du budget et des
chiffres effectifs de l'exercice précédent. Le·la caissier·ère saisit les montants
(positifs, aussi pour les charges ; les champs vides comptent comme 0) et enregistre ; les totaux et
le résultat budgété sont calculés à l'enregistrement. Le choix de l'exercice propose aussi l'année
à venir, pour préparer le budget de l'assemblée générale.

* **Reprendre le budget de l'année précédente** : pour un exercice sans budget, un clic reprend les
  montants de l'année précédente comme point de départ (les comptes fermés depuis sont omis).
  Adaptez et enregistrez.
* Dans les **comptes annuels**, le compte de résultat reçoit alors deux colonnes de plus : *Budget*
  et *Écart* (effectif moins budget). Moins de produits ou plus de charges que prévu apparaît en
  rouge. Pour un exercice en cours, le budget reste celui de l'année entière.
* Le budget est un plan, pas une écriture : il est enregistré sous `budget/<année>.yaml`
  (compte : montant) dans le répertoire de données, chaque modification est un commit et la
  comptabilité reste inchangée. Le budget d'un exercice clôturé ne peut plus être modifié. Le comité
  et les vérificateur·trice·s des comptes le consultent, le·la caissier·ère le modifie.

![Clôture annuelle](screenshots/fr/14-year-close.png "La clôture annuelle vérifie les livres avant de verrouiller la période.")

La **clôture annuelle** vérifie d'abord que :

* la comptabilité ne contient pas d'erreur,
* l'exercice est terminé,
* le bilan est équilibré,
* les données git passent le contrôle d'intégrité.

Les factures ouvertes ne sont qu'une remarque, car elles restent au bilan comme créances. Une fois
que la caissière a confirmé en tapant l'exercice :

* les écritures datées de l'exercice clôturé sont refusées (les corrections vont dans l'exercice
  suivant),
* un tag git `abschluss-<année>` fige durablement l'état des livres clôturés. Toute modification
  ultérieure est détectable (art. 3 Olico). Pour un exercice qui ne suit pas l'année civile, le tag
  porte le nom des deux années, p. ex. `abschluss-2025-26` ; il enregistre aussi le résultat de
  l'exercice.

Les exercices se clôturent **un par un, le plus ancien d'abord** : la page propose toujours le
premier exercice pas encore clôturé et indique jusqu'à quelle date les livres sont clôturés. Aucune
écriture de clôture n'est nécessaire : le bilan reporte lui-même le résultat, comme *Résultats
reportés* et *Résultat <année>* sous la fortune de l'association. Un bilan d'ouverture ne se
comptabilise qu'une fois, au début avec Zäme (une *Écriture (débit/crédit)* contre *Fortune de
l'association*).

## Modules

![Modules](screenshots/fr/31-modules.png "« Modules » : activer ou désactiver les modules optionnels par association ; la désactivation masque le module sans rien supprimer.")

Les membres et la comptabilité sont toujours inclus. Tout le reste est un **module** qu'un·e
administrateur·trice active sous **Administration → Modules** lorsque l'association en a besoin. Ainsi, une petite
association ne voit que ce qu'elle utilise :

| Module | Ce qu'il apporte | Nécessite |
|---|---|---|
| Cotisations des membres | factures de cotisation avec QR-facture, lettres PDF, paiements | – |
| Rappels | niveaux de rappel, frais et lettres de rappel | Cotisations des membres |
| Import bancaire | fichiers bancaires camt, attribution aux factures, versements des notes de frais et des décomptes de salaire ; chaque ligne n'est comptabilisée qu'une fois, même si des relevés se chevauchent | – |
| E-mail | factures, rappels, invitations d'accès, messages de groupe, convocations à l'assemblée générale, confirmations d'événements et circulaires par e-mail | SMTP sur le serveur |
| Inscription en ligne | le formulaire public sous `/apply` | – |
| Groupes & dates | groupes, messages, séances, sondages de dates, abonnement au calendrier | – |
| Budget | budget par exercice, budget et écart dans les comptes annuels | – |
| Frais | notes de frais avec quittance, approbation et écriture, fichier de paiement pain.001 | – |
| Assemblée générale | ordre du jour, convocation dans le délai, présence, votes et élections, procès-verbal | – |
| Ménages | membres regroupés en ménages, une facture de cotisation par ménage à la personne de contact, cotisation famille | Cotisations des membres |
| Dons | dons par donateur·trice (membres et donateur·trice·s externes), attestation de dons annuelle en PDF, impression groupée | – |
| TWINT | Codes TWINT du portail TWINT par groupe, événement ou usage, le code QR sur la page et comme affiche, versements comptabilisés par code avec commission et projet (désactivé aussi dans les répertoires de données d'avant les modules) | – |
| Engagements et salaires | engagements, heures et interventions, décomptes de salaire avec AVS/AI/APG, AC, LAA, CAF et les règles des salaires de minime importance, écritures, versement par pain.001 et rapprochement bancaire, déclaration des salaires, données du certificat de salaire (désactivé aussi dans les répertoires d'avant les modules) | – |
| Inventaire | objets avec numéro de série, valeur et emplacement, prêt aux membres avec historique | – |
| Documents | statuts, règlements, procès-verbaux avec versions, pour le comité ou tous les membres ; lien vers les statuts en vigueur | – |
| Carnets d'adresses | carnet vCard par groupe, visibilité par membre, adresses de liste, carnets et calendriers sur un serveur CalDAV/CardDAV | Groupes & dates |
| Jetons API | jetons en lecture seule pour d'autres programmes, avec domaine, expiration, dernière utilisation et révocation (désactivé aussi dans les répertoires de données d'avant les modules) | – |
| Événements | événements avec inscription aussi sans login, places, liste d'attente, liste en CSV, confirmation par e-mail, données des invités supprimées après l'événement (désactivé aussi dans les répertoires de données d'avant les modules) | Groupes & dates |
| Connexion avec OpenID Connect | connexion avec le compte d'un service de connexion (Keycloak, Authentik, Nextcloud, Microsoft, Google, un service d'hébergement), associé à l'accès Zäme ; configurée par le comité, l'exploitant ou un service d'hébergement (désactivé aussi dans les répertoires de données d'avant les modules) | – |

* **Désactiver ne supprime rien.** Les données restent dans le répertoire de données et
  réapparaissent dès que le module est réactivé. Les écritures d'un module (factures, paiements,
  frais de rappel) restent dans le journal et les comptes annuels.
* Un module désactivé disparaît entièrement : entrées de menu, cartes de l'aperçu, paramètres, ses
  pages et liens publics (`/apply`, `/signup`, abonnement au calendrier). Les e-mails en attente ne
  partent plus.
* L'**export des données personnelles** d'un membre contient toujours tout ce qui est enregistré à
  son sujet, y compris les données de modules désactivés.
* Un module qui en nécessite un autre ne peut être activé qu'avec celui-ci ; Zäme l'explique au lieu
  d'activer quoi que ce soit en silence.
* **Connexion avec OpenID Connect** ne peut pas être désactivée ici quand l'exploitant ou le
  service d'hébergement l'a configurée : certaines personnes n'ont peut-être alors aucun mot de
  passe. Un·e administrateur·trice ne peut la désactiver que si elle a été configurée
  sur la page *Connexion avec OpenID Connect*.
* Chaque modification est un commit, comme tout autre paramètre. Une nouvelle association démarre
  avec les cotisations seulement (`zaeme init --modules invoices,groups` pour en choisir d'autres).
* L'**aide** dans l'application suit aussi les modules : à côté des bases, elle a une courte carte
  pour chaque module activé (groupes, budget, circulaires, frais, assemblée générale, ménages,
  inventaire, documents, dons, engagements et salaires, carnets d'adresses, jetons API, événements,
  connexion avec OpenID Connect), pour les projets (pour qui voit la comptabilité) et pour la
  connexion à deux facteurs. *Aide → À propos de Zäme* indique la version et renvoie au code source
  de cette instance, comme l'exige la licence AGPL, et liste les extensions avec leur code source.

### Extensions

Un module dont seule votre association a besoin (un tirage au sort de tournoi, un formulaire
cantonal) peut être écrit en dehors de Zäme comme paquet Python : une **extension**. La personne qui
exploite Zäme l'installe et l'autorise ; elle apparaît alors sur la page **Modules** comme les
autres, marquée *Extension*, avec le paquet, sa version, un lien vers son code source et les
autorisations qu'elle ajoute, et reste désactivée jusqu'à ce que vous l'activiez. Les extensions
voient toutes les données de l'association : activez-en une seulement si vous faites confiance à sa
provenance. Une extension qui ne correspond pas à cette version de Zäme ou enfreint une règle est
affichée avec la raison et ne peut pas être activée ; tout le reste continue de fonctionner. Ses
données, ses paramètres et votre choix restent quand elle est désinstallée et reviennent dès
qu'elle est réinstallée.

Une fois activée, une extension peut ajouter des entrées de menu, des cartes sur l'aperçu, une
carte d'aide, des sections dans *Mes données* et sur la page du membre, et une carte dans les
*Paramètres*. Ses paramètres côté serveur font partie de la configuration de l'instance
(`ZAEME_MODULES__<CLÉ>__…`), définie par la personne qui exploite Zäme. Si une extension qui a
enregistré des données est désinstallée ou ne peut pas être chargée, l'export des données d'un
membre est quand même livré, avec une remarque qui nomme le module dont les données manquent, et
les membres sur lesquels elle détient des données ne peuvent pas être supprimés avant son retour,
pour que personne ne soit supprimé à moitié. Pour les développeur·euse·s :
[MODULES-AUTHORS.md](MODULES-AUTHORS.md) (en anglais).

## Paramètres

![Paramètres](screenshots/fr/16-settings.png "Données de l'association, IBAN pour les factures QR, options statutaires et catégories de membres avec leurs cotisations.")

Seul·e·s les administrateur·trice·s modifient les paramètres (**Administration → Paramètres**) ; chaque
enregistrement est un commit de `settings.yaml`.

* Nom, adresse et **adresse e-mail** de l'association, ainsi que l'**IBAN ou QR-IBAN** pour les
  QR-factures. Le **pays** est un code à deux lettres (CH, DE, FR …), comme l'exigent la QR-facture
  et le fichier de paiement. Les e-mails partent de l'adresse de l'association, à moins que la
  configuration du serveur n'indique un autre expéditeur ; les réponses lui parviennent alors quand
  même. Elle reçoit aussi les avis des nouvelles demandes d'adhésion, et des notes de frais quand
  aucun·e caissier·ère n'a d'adresse. S'il manque quelque chose pour les QR-factures (IBAN,
  adresse, une monnaie autre que CHF/EUR), un avertissement en haut de la page indique quoi.
* La **langue par défaut** pour la page de connexion et les nouveaux visiteurs.
* **Début de l'exercice**, pour les associations dont l'année ne suit pas l'année civile.
* **Délai de démission** (0 à 6 mois, voir art. 70 CC) et **délai de conservation** des données des
  anciens membres.
* Si l'association est **inscrite au registre du commerce**.
* **Catégories de membres** et leurs cotisations annuelles, par exemple membre actif, passif, junior
  et d'honneur (avec Ménages : *par ménage*).
* **Champs supplémentaires pour les membres** (voir *Gérer les membres*).
* **Niveaux de rappel** (avec le module Rappels) : désignation, jours et frais par niveau, et le
  nouveau délai de paiement après un rappel.
* **Délai de convocation et majorité** de l'assemblée générale (avec le module Assemblée
  générale), selon vos statuts.
* Le **texte sur l'exonération fiscale** et la **signature** des attestations de dons (avec le
  module Dons).
* Après combien de **jours** suivant un événement les inscriptions des non-membres sont supprimées
  (avec le module Événements, 30 par défaut).
* La **fenêtre d'adresse** de vos enveloppes (à droite ou à gauche) pour les lettres PDF.
* Liens vers les **statuts** et la **déclaration de protection des données** (affichés dans le
  formulaire d'inscription en ligne). Avec le module Documents, le lien vers les statuts peut
  renvoyer aux statuts en vigueur sous *Documents*. Avec le module Inscription en ligne, la page
  affiche l'adresse du formulaire public.
* **Envoi d'e-mails** (avec le module E-mail) : le serveur et l'expéditeur, combien d'e-mails sont
  en attente, les derniers échecs avec leur erreur, les derniers envois et *Envoyer un e-mail de
  test*. Le SMTP lui-même fait partie de la configuration du serveur. En mode test (défini par
  l'exploitant), Zäme se contente d'écrire chaque message comme fichier sur le serveur ; l'état
  l'indique.
* Les extensions qui ont des paramètres ajoutent leur propre carte en bas de la page.

Paramètres qui ont leur propre page : *Accès & rôles*, *Modules*, *Connexion avec OpenID Connect*,
*Calendriers et carnets d'adresses* (administrateur·trice·s) et, pour le·la caissier·ère,
*Salaires → Paramètres et taux*.

## Données, sauvegarde et partage

![Données et sauvegarde](screenshots/fr/17-data-backup.png "« Données & sauvegarde » : sauvegarde complète en un clic, contrôle d'intégrité, remote git privé et historique complet des modifications.")

Toutes les données se trouvent dans un seul répertoire de fichiers texte, qui est aussi un dépôt
git :

```
settings.yaml               paramètres de l'association : projets, choix des modules, niveaux de
                            rappel, remote git et les paramètres propres à chaque module (p. ex. employment:)
members/M0001.yaml          un fichier par membre (avec les champs supplémentaires)
access/users.yaml           accès (empreintes de mots de passe uniquement) et rôles
ledger/main.beancount       comptabilité (beancount)
ledger/accounts.beancount   plan comptable
ledger/years/2026.beancount écritures de l'exercice (le projet comme tag #projekt-<clé>)
documents/2026/…            justificatifs ; invoices/ et reminders/ : lettres telles qu'envoyées ; bank/ :
                            fichiers bancaires importés ; expenses/ : quittances des notes de frais ;
                            donations/ : attestations de dons établies ; employment/ : décomptes de
                            salaire ; assembly/ : convocations, procès-verbaux
groups/<clé>/               un groupe avec ses messages et ses séances (module Groupes)
events/<id>/event.yaml      un événement ; ses inscriptions dans signups.yaml (module Événements)
budget/2026.yaml            budget de l'exercice (module Budget)
expenses/S2026-0001.yaml    une note de frais (module Frais)
assembly/A2027-01.yaml      une assemblée générale (module Assemblée générale)
households/H0001.yaml       un ménage avec personne de contact et historique (module Ménages)
donors/D0001.yaml           un·e donateur·trice externe avec nom et adresse (module Dons)
inventory/I0001.yaml        un objet avec ses prêts (module Inventaire)
documents/association/DOK0001/  un document de l'association : document.yaml et ses versions
                            v1.pdf, v2.odt … (module Documents)
employment/E0001.yaml       un engagement ; people/ personnes externes, entries/<année>/ heures et
                            interventions, payslips/<année>/, rates/<année>.yaml (module Engagements et salaires)
log/2026.jsonl              journal des événements : rappels, e-mails, circulaires, demandes,
                            attestations de dons, jetons API, deux facteurs et OpenID Connect,
                            connexion au serveur de calendriers, inscriptions supprimées, étapes des
                            salaires (numéros de membre uniquement, une ligne JSON par événement)
```

* **Chaque modification est un commit.** Son auteur est la personne connectée (nom et e-mail de sa
  fiche de membre), et le message se termine par son accès, p. ex. `Einstellungen geändert [anna]`.
  Les modifications sans personne connectée sont commitées au nom de *Zäme* et marquées `[system]` :
  le travail du worker, les formulaires publics comme la demande d'adhésion en ligne ou une
  inscription à un événement, et les démissions qui prennent effet. Un fichier modifié à la main sur
  le serveur est commité à part comme *Manuelle Änderungen übernommen* (modifications manuelles
  reprises) avant le prochain enregistrement dans l'application : il n'est ainsi jamais perdu ni
  attribué à quelqu'un d'autre. Les messages de commit restent en allemand quelle que soit la langue
  de l'interface, car ils forment la piste d'audit.
* **Qui peut faire quoi :** les caissier·ère·s et les administrateur·trice·s ouvrent *Données &
  sauvegarde* : télécharger la sauvegarde, vérifier l'intégrité, pousser et récupérer. Seul·e un·e
  administrateur·trice saisit ou modifie le remote.
* **Sauvegarde :** « Télécharger la sauvegarde complète » télécharge un seul fichier avec tout
  l'historique. Pour restaurer : `git clone zaeme-backup-….bundle`. Une simple copie du répertoire
  ou un `git clone` fonctionnent aussi.
* **Partage :** saisir un remote git **privé**, par exemple sur GitHub, GitLab ou Gitea. Les
  modifications peuvent être poussées automatiquement après chaque enregistrement, ou poussées et
  récupérées à la main. L'adresse commence par `git@`, `ssh://` ou `https://` (ou est un dossier sur
  le serveur) ; Zäme refuse une adresse qui contient un mot de passe ou un jeton, car
  `settings.yaml` est commité et poussé : utilisez plutôt une clé de déploiement SSH du serveur ou
  un git credential helper. **Récupérer** ne reprend que des modifications qui font suite aux vôtres
  (fast-forward) ; si les deux côtés ont changé, le message de git est affiché et rien n'est
  fusionné. Pousser envoie aussi les tags de clôture. Si un push automatique échoue (remote
  injoignable, clé révoquée), la page affiche l'erreur en rouge, et le worker réessaie toutes les
  15 minutes jusqu'à ce que cela fonctionne.
* **Vérifier l'intégrité :** exécute `git fsck`, contrôle la comptabilité et signale les
  modifications du répertoire qui ne sont pas encore commitées. À utiliser régulièrement, car
  l'art. 10 Olico demande de vérifier les supports de données.
* La page liste aussi les **clôtures** (tags git comme `abschluss-2026`), l'**historique des
  modifications** (les 40 dernières modifications, avec auteur et heure) et, quand quelque chose est
  en attente ou a échoué, les **tâches en arrière-plan** avec leur numéro de tentative et leur
  erreur.
* **Format ouvert :** les livres s'ouvrent avec d'autres outils beancount comme Fava ou
  `bean-query`. Les membres, les paramètres et les données des modules sont de simples fichiers YAML.
* **Modifier à la main :** les fichiers YAML s'ouvrent dans n'importe quel éditeur de texte. Un
  commentaire (`# …`) écrit dans un fichier est conservé lorsque l'application l'enregistre plus
  tard ; une faute de frappe est signalée avec le fichier et la ligne au lieu de bloquer une page.
  Mettez entre guillemets un texte qui ressemble à un nombre, une date ou oui/non
  (`postcode: '0123'`) ; l'application fait de même en écrivant. Les répertoires des anciennes
  versions (fichiers JSON) sont convertis une fois, en un seul commit, au prochain démarrage.
* **Interface décrite :** chaque réponse de l'interface JSON a une forme fixe et documentée
  (OpenAPI, montants toujours en texte comme « 12.50 »). L'application web est vérifiée par
  rapport à elle avant chaque version : une mise à jour ne laisse pas de page aux champs vides.
* **Un clic, une modification :** pendant l'enregistrement, le bouton est grisé, et un double clic
  ne comptabilise jamais un paiement deux fois, n'importe pas deux fois un fichier bancaire et
  n'envoie pas deux fois une circulaire.
* **Conservé uniquement sur le serveur, jamais commité :** `.zaeme/` contient le secret de session,
  les clés de la connexion à deux facteurs, les empreintes des jetons API, les liens d'abonnement au
  calendrier, la connexion CalDAV/CardDAV et le client OpenID Connect avec les associations de
  comptes (mots de passe chiffrés), la file des tâches en arrière-plan et les fichiers en attente de
  confirmation. Rien de tout cela ne figure dans le fichier de sauvegarde ni sur le remote git.
  **Après une restauration à partir du seul fichier de sauvegarde ou du remote**, chacun·e
  configure à nouveau la connexion à deux facteurs, les jetons API et les abonnements au calendrier
  sont créés à nouveau, et le serveur de calendriers et la connexion OpenID Connect (s'ils sont
  utilisés) sont reconnectés ; les membres, la comptabilité et les documents sont complets. Pour
  tout garder, l'exploitant fait une copie instantanée de tout le répertoire de données (ou du
  volume Docker).

> Les données contiennent des données personnelles. Ne les stockez que dans des dépôts **privés** et
> n'en donnez l'accès qu'au comité.
{: .warn }

### Ce qui tourne en arrière-plan

Un deuxième programme, le **worker**, tourne à côté de l'application et fait tout ce qui est lent
ou doit être réessayé. Personne n'a besoin de le lancer à la main : Docker le démarre avec
l'application.

* Il envoie les e-mails (factures, rappels, circulaires, invitations, liens de mot de passe),
  archive comme pièces les PDF des factures, des rappels, des attestations de dons et des décomptes
  de salaire, pousse vers le remote git, teste et synchronise le serveur de calendriers et de
  carnets d'adresses, et supprime les inscriptions des non-membres après les événements.
* **Une fois par heure**, il fait le ménage : les démissions dont la date est passée prennent effet
  (statut *Sorti·e*), les fichiers bancaires chargés que personne n'a confirmés sont supprimés après
  une semaine, les traces des tâches terminées après 30 jours.
* Une tâche qui échoue (serveur de messagerie en panne, remote injoignable) est réessayée jusqu'à
  six fois, à des intervalles croissants de 30 secondes jusqu'à une heure. Les tâches échouées sont
  listées avec leur erreur sous *Données & sauvegarde*.
* Si un module est désactivé, ses tâches en attente sont abandonnées (les e-mails en attente ne
  partent pas). Une tâche d'une extension qui n'est pas installée en ce moment attend son retour.

### Ligne de commande (pour la personne qui exploite le serveur)

La plupart du travail se fait dans l'application. Sur le serveur, `zaeme` a aussi ces commandes
(`zaeme --help` les liste) :

* `zaeme init <rép> --name "…" --lang fr --modules invoices,groups` : une nouvelle association avec
  son premier administrateur ou sa première administratrice ; catégories et plan comptable dans la
  langue choisie (modules : une liste, `all` ou `none` ; par défaut : cotisations seulement). Sans
  mot de passe, la commande affiche un lien d'invitation.
* `zaeme reset-password <rép> <accès>` : un nouveau lien de réinitialisation, par exemple quand le
  seul administrateur a oublié son mot de passe et que l'e-mail n'est pas configuré.
  `zaeme adduser <rép> M0001 anna --roles admin,board` crée un accès avec un lien d'invitation.
* `zaeme check <rép>` : le contrôle d'intégrité (comptabilité, git, modifications non commitées).
* `zaeme import-members <rép> membres.csv` : import en nombre (voir *Gérer les membres*).
* `zaeme archive-invoices <rép>` : archive les PDF des anciennes factures et des rappels
  (`--dry-run` les liste d'abord).
* `zaeme migrate <rép>` : convertit en YAML les fichiers JSON d'un ancien répertoire de données, en
  un seul commit (sinon, cela se fait au prochain démarrage ; `--dry-run` les liste).
* `zaeme modules list` : chaque module avec son état (intégré, extension, défectueux, non autorisé).
* `zaeme demo <rép> --lang fr` : l'association de démonstration ; `zaeme serve <rép>` démarre le
  serveur. `zaeme-worker <rép> --once` exécute une fois les tâches en arrière-plan échues.

## Exploiter Zäme

Chaque association a son propre Zäme : ses propres données, ses accès et son processus serveur. Rien
n'est partagé avec d'autres associations.

* **Auto-hébergé avec Docker :** `docker compose up -d` démarre trois petits conteneurs
  (l'application web, le serveur et le worker) qui partagent un volume de données. Avec
  `ZAEME_DOMAIN`, le serveur web obtient lui-même un certificat HTTPS ; derrière votre propre proxy,
  définissez `ZAEME_BASE_URL` sur l'adresse publique. Au premier démarrage, `ZAEME_SEED__NAME`,
  `__FIRST_NAME` et `__LAST_NAME` créent l'association, et le lien d'invitation du premier
  administrateur figure dans le journal du serveur. L'e-mail se configure avec `ZAEME_SMTP__*`.
* **Avec un service d'hébergement :** le service crée l'association et envoie au premier
  administrateur un lien d'invitation (valable 14 jours, à usage unique) ; il ne connaît jamais le
  mot de passe. Il peut choisir les premiers modules et fournir le serveur de calendriers et de
  carnets d'adresses ainsi que la connexion OpenID Connect, qui sont alors affichés en lecture
  seule. Détails : [HOSTING.md](HOSTING.md).
* *Aide → À propos de Zäme* indique la version et, si l'exploitant a modifié Zäme, où se trouve le
  code source de cette instance (AGPL-3.0, `ZAEME_SOURCE_URL`), ainsi que la source de chaque
  extension.

## Le cadre juridique en bref

| Thème | Règle | Dans Zäme |
|---|---|---|
| Qui tient les livres | Le comité, selon les règles comptables du CO (art. 69a CC) | Rôle caissier·ère |
| Étendue | Associations non tenues de s'inscrire : recettes, dépenses et état du patrimoine seulement (art. 957, al. 2, CO) | Saisie simple des recettes et dépenses, partie double en arrière-plan |
| Principes | Complète, conforme à la vérité, chaque écriture avec justificatif, vérifiable (art. 957a CO) | Pièces numérotées, justificatifs joints, extournes au lieu de suppressions |
| Conservation | Livres et pièces 10 ans (art. 958f CO), documents électroniques inaltérables et vérifiables (Olico) | Historique git, tags de clôture, contrôle d'intégrité |
| Révision | Contrôle ordinaire seulement si 2 des seuils sont dépassés : bilan CHF 10 mio, chiffre d'affaires CHF 20 mio, 50 emplois à plein temps (art. 69b CC) ; sinon selon les statuts | Rôle vérificateur·trice en lecture seule, comptes annuels imprimables |
| Démission | 6 mois pour la fin de l'année, les statuts peuvent raccourcir (art. 70 CC) | Démission en ligne avec date calculée automatiquement |
| Cotisations | Seulement si les statuts les prévoient (art. 71 CC) | Catégories de cotisations dans les paramètres |
| Assemblée générale | Organe suprême ; décisions à la majorité des membres présents, sauf disposition contraire des statuts, seulement sur des objets annoncés (art. 64, 67 CC) | Délai de convocation et majorité dans les paramètres, décisions seulement sur les points annoncés, procès-verbal conservé dans git |
| Liste des membres | Associations inscrites : conservation 5 ans après la sortie (art. 61a CC) | Suppression seulement après le délai de conservation |
| Salaires | Décompte écrit (art. 323b CO), information écrite sur l'engagement (art. 330b CO), cotisations aux assurances sociales | Décompte de salaire en PDF dans la langue de la personne, archivé comme pièce, conservé 10 ans ; rappel d'informer par écrit |
| Droit d'accès | Chaque personne peut demander ce qui est enregistré à son sujet (art. 25 LPD) | Export en libre-service de toutes ses données, aussi des modules désactivés |
| Protection des données | Minimisation et sécurité des données (LPD) | Accès à ses seules données, inscriptions des invités supprimées après l'événement, journal des événements avec numéros de membre uniquement, mots de passe hachés |

Détails et sources : [RESEARCH.md](RESEARCH.md) (en allemand). Ceci n'est pas un conseil juridique.
Les statuts de l'association et le droit en vigueur font foi.

## Modifier ce document

Ce guide est du Markdown pur (`docs/FEATURES.fr.md`). Après modification, régénérez les versions
HTML et PDF, qui utilisent la feuille de style de l'application (`docs/assets/docs.css`) :

```
.venv/bin/pip install -e 'backend[docs]'
.venv/bin/python docs/build_docs.py --no-shots --lang fr   # HTML + PDF seulement
.venv/bin/python docs/build_docs.py --lang fr              # refaire aussi les captures
```

Le guide existe en anglais (`FEATURES.md`), en allemand (`FEATURES.de.md`) et en français
(`FEATURES.fr.md`) ; `--lang fr` limite une construction à une seule langue. Les images utilisent leur titre Markdown comme légende :
`![texte alternatif](screenshots/fr/fichier.png "Légende sous l'image")`. Les captures d'écran
proviennent toujours d'une association de démonstration fraîchement créée dans la langue du
document. Les captures montrent la vraie application (`frontend/dist`, construite d'abord avec `npm run build` ;
`--no-build` garde la version existante). Elles nécessitent Chromium ou Chrome, et `pdftoppm` pour la
lettre PDF.

Les textes de l'interface se trouvent dans `frontend/src/locale/fr.json`, `it.json` et `en.json` (la langue
source est l'allemand ; les textes italiens n'ont pas encore été relus par une personne de langue
maternelle italienne ; `npm run i18n` liste les traductions manquantes), les messages du serveur
dans `backend/src/zaeme/locale/` (`python -m zaeme.core.i18n`).
