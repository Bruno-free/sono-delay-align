# sono-delay-align

Programme d'**alignement temporel têtes + SUB** par mesure acoustique.
Il joue un balayage de fréquences (sweep) dans la sono, enregistre le résultat avec un
micro de mesure, et calcule **quel voie retarder et de combien** pour que les têtes et
les SUB soient **en phase à la fréquence de croisement** (90 Hz par défaut).

Conçu pour la configuration suivante :

- **Micro** : Behringer ECM8000 (alimentation fantôme 48 V)
- **Console / interface audio** : Allen & Heath CQ-20B (USB)
- **Diffusion** : têtes RCF ART 912-A + SUB sur ampli avec DSP (délai réglable)
- **Ordinateur** : Windows 10/11

## Récupérer le programme (sans Git)

1. Sur la page du dépôt, cliquer sur le bouton vert **Code** puis **Download ZIP**.
2. Décompresser le ZIP dans un dossier, par exemple `Documents\sono-delay-align`.

## Installation sous Windows

1. Installer **Python 3.11 ou plus récent** depuis [python.org](https://www.python.org/downloads/windows/).
   Pendant l'installation, **cocher la case "Add python.exe to PATH"**.
2. Ouvrir le dossier du programme, cliquer dans la barre d'adresse de l'explorateur,
   taper `cmd` et valider : un terminal s'ouvre dans le bon dossier.
3. Dans ce terminal, taper :

   ```
   py -m pip install -r requirements.txt
   ```

## Câblage pour la mesure

- ECM8000 sur une **entrée XLR du CQ-20B**, avec le **48 V enclenché**.
- CQ-20B relié au PC en **USB** (il sert à la fois à émettre le sweep et à enregistrer le micro).
- Les sorties master L/R attaquent le split habituel (ampli SUB + têtes).
- **Baisser le volume avant la première mesure**, puis monter progressivement : le sweep
  est un signal de mesure puissant.

## Utilisation

Lancer dans le terminal :

```
py main.py
```

Le programme pose quelques questions (périphérique CQ-20B dans la liste, canaux de
sortie L/R, fréquence de croisement — **90 Hz** dans votre cas), puis guide la mesure :

1. Placer le micro **au point d'écoute**, à hauteur d'oreille, loin des murs si possible.
2. **Éteindre les SUB** (seules les têtes jouent) → valider : une mesure de ~5 s est faite.
3. **Éteindre les têtes, allumer les SUB** → valider : deuxième mesure.
4. Le résultat s'affiche, par exemple :

   ```
   --- Côté L ---
   Son direct : têtes à 12,34 ms | SUB à 14,56 ms
   Les SUB arrivent 2,23 ms après les têtes.
   => Retarder les TÊTES de 2,23 ms
      équivalents : 76 cm | 107 échantillons à 48 kHz | 214 échantillons à 96 kHz
   Phase à 90 Hz : avant 72° | après correction 3°
   Qualité de la corrélation : 87 %
   ```

5. **Reporter le délai dans le DSP** de l'ampli ou des têtes concernées, côté par côté.
6. **Relancer le programme** pour vérifier : le délai restant doit être proche de 0 ms
   et la phase après correction proche de 0°.

Un fichier `rapport_alignement.json` est écrit dans le dossier à chaque session.

### Fichier de calibration du micro (optionnel)

Des fichiers de calibration pour l'ECM8000 sont disponibles gratuitement (recherche
"ECM8000 calibration file", par exemple chez Cross-Spectrum Labs). Le programme accepte
les fichiers texte de type `fréquence gain_dB` par ligne. Sans calibration, la mesure de
délai reste valable (la calibration corrige surtout le niveau en fréquence).

## Principe de mesure

1. Émission d'un **log-sweep** 20 Hz – 16 kHz (3 s) et enregistrement simultané.
2. **Déconvolution** du signal enregistré pour obtenir la réponse impulsionnelle de chaque voie.
3. Détection du **son direct** de chaque voie (têtes seules, puis SUB seuls).
4. **Filtrage dans la bande du croisement** (60–120 Hz pour un croisement à 90 Hz) et
   **corrélation croisée** des deux réponses : le retard retenu est celui qui aligne les
   formes d'onde dans cette bande, c'est-à-dire qui **met les phases en accord à 90 Hz**.
   La détection du son direct sert à lever l'ambiguïté de période (à 90 Hz, une période
   dure ~11 ms).
5. Conversion du délai en **ms**, **cm** et **échantillons** (48/96 kHz) pour le DSP.

## Limites connues (prototype v0.1)

- Le cœur de calcul est **validé par tests sur signaux synthétiques** (délais retrouvés à
  ±0,2 ms près, avec filtres et bruit), mais la partie capture audio n'a **pas encore été
  testée sur votre matériel** : les premiers essais réels peuvent demander des ajustements
  (choix des canaux, niveaux).
- L'alignement n'est valable **qu'au point de mesure** et **à la fréquence de croisement** :
  ailleurs dans la salle, l'écart géométrique change. Répéter la mesure à plusieurs positions.
- Le programme ne règle **pas les niveaux** (gain) entre têtes et SUB, seulement le délai.
- Si la qualité de corrélation reste faible ou si la phase après correction avoisine 180°,
  vérifier le branchement, le niveau, et une éventuelle **inversion de polarité** sur une voie.
- Les réflexions de la salle peuvent perturber la mesure : viser un niveau de sweep bien
  au-dessus du bruit ambiant et éviter les positions contre un mur.

## Tests

```
py -m pip install pytest
py -m pytest tests/
```

## Structure

- `main.py` : programme principal, dialogue guidé en français
- `sono_align/sweep.py` : génération du sweep et déconvolution
- `sono_align/dsp.py` : filtrage, détection du son direct, corrélation croisée, phase
- `sono_align/analysis.py` : calcul du délai à appliquer et mise en forme du résultat
- `sono_align/audio.py` : lecture/enregistrement duplex via le CQ-20B
- `sono_align/calibration.py` : correction optionnelle de la réponse du micro
- `tests/` : tests du calcul sur signaux synthétiques
