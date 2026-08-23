# language: fr
Fonctionnalité: Reconstruction du polygone d'une pièce à partir du relevé de murs

  Scénario: Une pièce rectangulaire se referme parfaitement
    Étant donné une pièce carrée de 300cm de côté
    Quand je demande le polygone de la pièce avec une tolérance de 15cm
    Alors le polygone est fermé
    Et l'écart de fermeture est de 0.0cm

  Scénario: Le jeu de données réel se referme dans la tolérance
    Étant donné le jeu de données réel "data/ma_piece.json"
    Quand je demande le polygone de la pièce avec une tolérance de 15cm
    Alors le polygone est fermé
    Et l'écart de fermeture est inférieur à 15cm

  Scénario: Un écart de fermeture trop grand est signalé
    Étant donné une pièce dont le dernier mur laisse un écart de 50cm
    Quand je demande le polygone de la pièce avec une tolérance de 15cm
    Alors une erreur de fermeture est levée
