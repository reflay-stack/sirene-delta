# Contribuer à Sirene Delta

Installez le projet dans un environnement Python 3.10 ou plus récent, puis lancez les tests avec la bibliothèque standard.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

Une contribution qui modifie un indicateur devrait inclure un exemple fictif avec deux vues du même SIRET et le résultat attendu. Gardez les distinctions entre disparition, fermeture, diffusion partielle et changement de nomenclature. Les rapports restent agrégés par commune.

Pour signaler un problème, joignez la version de Python, la commande, les deux dates de stock et le résultat attendu. Reconstituez le cas avec les seules colonnes lues par l’outil et des identifiants fictifs. Ne joignez pas de stocks réels ni de coordonnées personnelles.
