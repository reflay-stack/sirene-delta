# Sirene Delta

**Comparez deux éditions de la base Sirene, commune par commune.**

Sirene Delta transforme deux stocks d’établissements de l’Insee en tableaux de suivi territorial. Il est conçu pour les observatoires locaux, journalistes de données et analystes qui ont besoin de comparer des éditions à périmètre constant.

Le rapport présente le nombre d’établissements actifs, les fermetures et reprises administratives observées, les changements de commune et les changements de diffusion du stock. Les résultats sont agrégés par code commune INSEE. Le traitement se fait sur votre machine avec Python 3.10 ou plus récent.

## Essayer en une minute

Depuis un clone ou une copie du dépôt :

```sh
python -m pip install .
sirene-delta examples/avant.csv examples/apres.csv --date-avant 2026-10-31 --date-apres 2026-11-30 --commune 74281 --commune 74119 --format md
```

Sous Windows, utilisez `py -m pip install .` si la commande `python` est indisponible. Les fichiers d’exemple sont **entièrement fictifs** et illustrent des cas de transition sur les codes INSEE de Thonon-les-Bains et d’Évian-les-Bains. Ils ne constituent pas une étude économique du Chablais.

| Commune | Actifs avant | Actifs après | Variation nette |
| --- | ---: | ---: | ---: |
| Évian-les-Bains (74119) | 2 | 4 | +2 |
| Thonon-les-Bains (74281) | 7 | 4 | −3 |

## Comparer vos fichiers

1. Conservez deux éditions distinctes de **StockEtablissement**, proposées par [l’Insee sur data.gouv.fr](https://www.data.gouv.fr/datasets/base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret). Une nouvelle édition remplace la précédente sur le portail.
2. Utilisez des CSV UTF-8 séparés par des virgules ou des points-virgules, directement ou dans un ZIP contenant un seul CSV. Gardez le même périmètre de collecte, avec les établissements actifs **et** fermés. Une extraction par commune peut masquer la destination d’un transfert hors du périmètre. Privilégiez deux stocks complets si ces transferts vous intéressent.
3. Renseignez la **date d’observation** de chaque édition et le code INSEE de chaque commune. Les fichiers mis en ligne au début d’un mois représentent généralement le registre au dernier jour du mois précédent.

```sh
sirene-delta stock-avant.zip stock-apres.zip --date-avant 2026-10-31 --date-apres 2026-11-30 --commune 74281 --commune 74119 --format csv --sortie chablais.csv
```

Le JSON (par défaut) est adapté à une intégration. Le CSV s’ouvre dans un tableur. Le Markdown (`--format md`) sert à relire un rapport ou à documenter une analyse. La sortie standard est utilisée sans `--sortie`.

### Utiliser un stock Parquet

Préparez vos fichiers avec [DuckDB](https://duckdb.org/docs/stable/data/parquet/overview) avant de les passer à Sirene Delta. Cette requête conserve les six colonnes nécessaires et toutes les communes pour permettre le rapprochement des transferts.

```sql
COPY (
  SELECT siret, statutDiffusionEtablissement, etatAdministratifEtablissement,
         codeCommuneEtablissement, activitePrincipaleEtablissement,
         nomenclatureActivitePrincipaleEtablissement
  FROM read_parquet('StockEtablissement.parquet')
) TO 'stock.csv' (FORMAT CSV, HEADER);
```

Exécutez cette conversion une fois par édition. La lecture native de Parquet reste un axe de contribution.

## Lire les résultats

| Indicateur | Définition |
| --- | --- |
| Actifs avant et après | Établissements en statut administratif `A` et diffusion `O`, déclarés dans la commune à chaque date. L’unité de rapprochement est le SIRET. |
| Apparition ou disparition active | Un établissement actif de la commune est absent de l’autre fichier. Une extraction différente ou une correction du registre peuvent produire ce mouvement. |
| Fermeture ou reprise observée | Le même SIRET en diffusion `O` passe entre `A` et `F`. La fermeture est attribuée à la commune active avant, la reprise à la commune active après. |
| Transfert entrant ou sortant | Le même SIRET est actif et en diffusion `O` des deux côtés et son code commune valide a changé. Un déménagement donnant lieu à un nouveau SIRET apparaît selon les états des deux identifiants. |
| Entrée ou sortie de diffusion | Un actif en diffusion `O` figure en diffusion partielle `P` dans l’autre édition. |
| Autres entrées ou sorties | Le dossier existe des deux côtés, avec un statut ou une commune insuffisants pour classer le mouvement. |
| Changement d’activité | Le code d’activité change à nomenclature identique chez un actif de même commune, avec les deux codes renseignés. |
| Changement de nomenclature | La nomenclature déclarée change chez un actif de même commune. Cette catégorie permet d’identifier la transition NAF2025 à part des changements d’activité. |

Les mouvements d’entrée et de sortie expliquent la variation du stock actif. Les variations d’activité et de nomenclature sont des renseignements complémentaires. L’outil lit deux états du répertoire : des événements intermédiaires peuvent échapper à la comparaison, et les dates entrées sont celles des éditions telles que vous les déclarez.

Le rapport contient des codes communes, des dates et des comptes. Le rapprochement utilise les SIRET en mémoire. Les colonnes d’identité et d’adresse ne sont pas utilisées. La mémoire croît avec le nombre d’établissements actifs du périmètre étudié. Avec des stocks nationaux, le programme parcourt chaque fichier jusqu’à deux fois, ce qui peut prendre du temps.

## Outils comparés

| Outil | Ce qu’il apporte | Cas d’usage de Sirene Delta |
| --- | --- | --- |
| [Annuaire des Entreprises](https://annuaire-entreprises.data.gouv.fr/export-sirene) | Téléchargement d’une liste d’établissements selon des filtres. | Transformer des éditions compatibles en indicateurs de flux comparables. |
| [Pynsee](https://pynsee.readthedocs.io/en/latest/) | Client Python pour chercher et télécharger des données de l’Insee et de l’IGN, avec un module Sirene. | Produire un rapport local à partir de deux fichiers déjà disponibles. |
| [DuckDB](https://duckdb.org/docs/stable/data/parquet/overview) | Requêtes tabulaires et lecture Parquet. | Fournir des règles documentées et des exemples de comparaison directement utilisables. |

## Contribuer

Essayez l’exemple fictif, puis signalez un écart sur deux éditions du même périmètre avec la commande, les dates et un extrait **fictif** qui reproduit le problème. Les corrections de documentation, la lecture native de Parquet et les mesures de temps de traitement sur les stocks complets sont bienvenues. Voir [CONTRIBUTING.md](CONTRIBUTING.md).

Le code est sous [licence MIT](LICENSE). Les fichiers Sirene utilisés en entrée restent régis par les conditions du fournisseur.
