# language: fr
Fonctionnalité: Découpe autour d'un obstacle interne

  Scénario: Un obstacle interne crée une encoche dans la rangée concernée
    Étant donné une pièce carrée de 300cm de côté
    Et une lame de 90cm de long et 100cm de large avec un décalage minimal de joint de 0.333
    Et un obstacle interne de 100cm sur 50cm à la position (-200, -150)
    Quand je génère le plan de découpe en quinconce
    Alors la rangée 1 comporte 2 segments distincts
    Et ces segments encadrent l'obstacle de part et d'autre
