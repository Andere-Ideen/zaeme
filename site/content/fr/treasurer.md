---
title: Pour la caisse
menu: Pour la caisse
description: Ce que Zäme offre au caissier ou à la caissière et aux vérificateur·trice·s des comptes, de l'écriture simple à la clôture annuelle.
order: 21
hidden: true
---

Vous tenez la caisse de l'association, ou vous la vérifiez comme vérificateur·trice des comptes. Zäme garde le quotidien simple, et les livres restent propres et vérifiables.

![Saisir une dépense](/docs/screenshots/fr/08-book-expense.png)

## Comptabiliser avec des formulaires simples

Au quotidien, vous saisissez seulement une **recette** ou une **dépense** : date, montant, libellé, compte d'encaissement ou de paiement et type. Derrière, il y a une vraie comptabilité en partie double au format ouvert beancount, avec un plan comptable qui suit le **plan comptable PME** suisse. Le bilan et le compte de résultat en découlent automatiquement. Pour le bilan d'ouverture ou un transfert, il y a le formulaire **Écriture (débit/crédit)**.

* Chaque écriture reçoit un numéro de pièce continu. Vous y joignez directement un PDF ou une photo de la quittance.
* Les écritures ne sont **jamais modifiées ni supprimées**. Une erreur se corrige par une **extourne** avec un motif, puis une nouvelle écriture correcte (art. 957a CO).
* Avec les **projets** (centres de coûts), vous voyez produits, charges et résultat, par exemple pour la fête d'été ou la section jeunesse.

Plus de détails dans le guide, sous [Comptabilité](/docs/FEATURES.fr.html#comptabilite).

## Cotisations, factures QR et rappels

Avec le module **Cotisations des membres**, vous facturez les cotisations annuelles en un clic : période, date et catégories, et Zäme crée chaque facture avec la **section paiement QR** suisse. Un second passage saute les membres déjà facturés. Vous imprimez les factures ouvertes en un seul PDF pour enveloppe à fenêtre, ou vous les envoyez avec le module E-mail. Le statut de chaque facture découle des écritures.

Le module optionnel **Rappels** montre les factures échues avec le niveau suivant. Vous réglez vous-même les niveaux, délais et frais. Voir [Factures et QR-facture](/docs/FEATURES.fr.html#factures-et-qr-facture).

## Import bancaire

Avec le module optionnel **Import bancaire**, vous chargez l'extrait de compte (camt.053) ou l'avis de crédit (camt.054) de l'e-banking. Zäme attribue les paiements aux factures par la référence, le numéro de facture ou le montant et le nom. Vous vérifiez chaque ligne avant de comptabiliser, et chaque ligne bancaire n'est comptabilisée qu'une fois. Voir [Import bancaire](/docs/FEATURES.fr.html#import-bancaire).

## Frais, dons et budget

* **TWINT** (module optionnel) : les codes du portail TWINT, un par groupe, événement ou usage, apparaissent sur la page du groupe ou de l'événement et comme affiche. Vous saisissez le versement hebdomadaire par code avec sa commission, et Zäme comptabilise correctement le produit, la commission et le projet.
* **Frais** (module optionnel) : les membres soumettent leurs frais avec la quittance, et les membres comme les personnes externes (statut *Externe*, avec leur propre login) décomptent aussi du travail : heures × tarif ou un montant. Zäme vous signale si la personne n'exerce pas d'activité indépendante, car il s'agit alors d'un salaire (AVS). Vous les approuvez et téléchargez un fichier de paiement **pain.001** pour l'e-banking. Vous y validez les paiements ; Zäme ne paie rien lui-même.
* **Dons** (module optionnel) : dons par donateur·trice et **attestations de dons** annuelles en PDF, numérotées et archivées une fois.
* **Budget** (module optionnel) : un budget par exercice, avec budget et écart dans les comptes annuels.

## Salaires

Si l'association paie quelques personnes, par exemple la direction musicale ou un entraîneur, le module optionnel **Engagements et salaires** aide : décomptes de salaire avec AVS/AI/APG et AC, règles des salaires de minime importance, versement par pain.001 et données pour la déclaration des salaires et le certificat de salaire. Il est pensé pour peu de personnes. Ce qu'il ne fait pas figure sous [Engagements et salaires](/docs/FEATURES.fr.html#engagements-et-salaires). Pour davantage de personnes, un logiciel de salaires ou une fiduciaire convient mieux.

## Comptes annuels et clôture

Les **comptes annuels** montrent le compte de résultat et le bilan avec l'exercice précédent et des lignes de signature pour la caisse et la vérification, prêts à imprimer. La **clôture annuelle** vérifie d'abord les livres et les données git. Ensuite l'exercice est verrouillé, et un tag git en fixe l'état. Voir [Comptes annuels et clôture](/docs/FEATURES.fr.html#comptes-annuels-et-cloture).

## Pour la vérification des comptes

Le rôle **vérificateur·trice des comptes** lit tous les livres et rapports, mais ne peut rien modifier et ne voit pas la liste des membres. Les noms sur les écritures, les frais et les dons restent visibles, car la vérification en a besoin.

* Chaque modification est un commit git avec la personne et l'heure. On voit ainsi qui a comptabilisé quoi et quand.
* Les livres et les pièces sont conservés dix ans (art. 958f CO). L'historique git et les tags de clôture rendent toute modification ultérieure détectable (Olico).

## Plus loin

* [Pour le comité](/fr/board.html)
* [Pour les membres](/fr/members.html)
