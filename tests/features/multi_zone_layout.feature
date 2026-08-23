# language: fr
Fonctionnalité: Calepinage multi-zones avec transition entre stratégies différentes

  Scénario: La pièce principale et sa zone annexe utilisent des stratégies différentes
    Étant donné une pièce principale carrée de 300cm de côté avec une porte au sud
    Et une zone annexe de 100cm sur 50cm accolée à la porte
    Et une lame de 90cm de long et 100cm de large avec un décalage minimal de joint de 0.333
    Quand je génère le calepinage de la pièce principale en quinconce nord-sud et de l'annexe en quinconce est-ouest
    Alors la ligne de transition relie les deux extrémités du mur de la porte
    Et le plan de la pièce principale ne signale aucun joint trop proche
    Et le plan de l'annexe ne signale aucun joint trop proche
