# language: fr
Fonctionnalité: Décalage minimal des joints entre rangées adjacentes

  Scénario: Le motif en quinconce respecte le décalage minimal
    Étant donné une lame de 90cm de long et 100cm de large avec un décalage minimal de joint de 0.333
    Et une pièce carrée de 300cm de côté
    Quand je génère le plan de découpe en quinconce
    Alors aucun joint de deux rangées adjacentes n'est trop proche
