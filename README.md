# sono-delay-align

Programme d'**alignement temporel têtes + SUB** par mesure acoustique, avec **interface
graphique sous Windows**. Il joue un balayage de fréquences (sweep) dans la sono,
enregistre le résultat avec un micro de mesure, et calcule **quelle voie retarder et de
combien** pour que les têtes et les SUB soient **en phase à la fréquence de croisement**
(90 Hz par défaut).

Conçu pour la configuration suivante :

- **Micro** : Behringer ECM8000 (alimentation fantôme 48 V)
- **Console / interface audio** : Allen & Heath CQ-20B (USB)
- **Diffusion** : têtes RCF ART 912-A + SUB sur ampli avec DSP (délai réglable)
- **Ordinateur** : Windows 10/11

## Récupérer le programme (sans Git)

1. Sur la page du dépôt ou de la branche contenant le programme, cliquer sur le bouton
   vert **Code** puis **Download ZIP**. Si le code est encore dans une pull request,
   ouvrir d'abord la branche indiquée dans cette PR.
2. Décompresser le ZIP dans un dossier, par exemple `Documents\sono-delay-align`.

## Installation et lancement sous Windows

1. Installer **Python 3.11 ou plus récent** depuis
   [python.org](https://www.python.org/downloads/windows/). Pendant l'installation,
   **cocher la case "Add python.exe to PATH"** et laisser l'option Tcl/Tk cochée.
2. Dans le dossier décompressé, **double-cliquer sur `DEMARRER.bat`**.
3. Au premier lancement, le fichier installe automatiquement les dépendances si
   nécessaire. Une connexion Internet est donc utile pour ce premier lancement.
4. La fenêtre **Alignement têtes + SUB** s'ouvre.

Si le double-clic ne fonctionne pas, ouvrir le dossier, taper `cmd` dans la barre
d'adresse, puis successivement :

```
py -m pip install -r requirements.txt
py main.py
```

## Câblage pour la mesure

- ECM8000 sur une **entrée XLR du CQ-20B**, avec le **48 V enclenché**.
- CQ-20B relié au PC en **USB** (il sert à la fois à émettre le sweep et à enregistrer le micro).
- Les sorties master L/R attaquent le split habituel (ampli SUB + têtes).
- **Baisser le volume avant la première mesure**, puis monter progressivement : le sweep
  est un signal de mesure puissant.

## Utilisation de l'interface graphique

1. Dans **Micro (entrée)** et **Sono (sortie)**, sélectionner le CQ-20B. Cliquer sur
   **Actualiser** s'il n'apparaît pas.
2. Choisir le **côté à régler** : Gauche (L), puis Droit (R) après avoir terminé le premier.
3. Ouvrir **les réglages avancés** pour vérifier les valeurs par défaut :
   - croisement : **90 Hz** ;
   - échantillonnage : **48000 Hz** ;
   - canal micro : **1** ;
   - sortie L : **1**, sortie R : **2**.
4. Placer le micro **au point d'écoute**, à hauteur d'oreille, loin des murs si possible.
5. **Éteindre les SUB** et laisser les têtes allumées, puis cliquer sur
   **« 1. Mesurer les têtes »**. Attendre environ 5 secondes sans changer les réglages.
6. **Éteindre les têtes et allumer les SUB**, puis cliquer sur **« 2. Mesurer les SUB »**.
7. Cliquer sur **« 3. Calculer le délai »**. Le résultat s'affiche clairement, par exemple :

   ```
   Retarder les TÊTES de 2,23 ms

   Équivalents : 76 cm | 107 échantillons à 48 kHz | 214 à 96 kHz
   Phase à 90 Hz : avant 72°, après correction 3°
   Qualité de la corrélation : 87 %
   ```

8. **Reporter le délai dans le DSP** de l'ampli ou des têtes concernées, puis choisir
   l'autre côté et recommencer.
9. Après avoir reporté les délais, **refaire les mesures** : le délai restant doit être
   proche de 0 ms et la phase après correction proche de 0°.

Un fichier `rapport_alignement.json` est enregistré dans le dossier du programme après
chaque calcul.

### Mode terminal

L'ancienne interface reste disponible pour le diagnostic :

```
py main.py --terminal
```

### Fichier de calibration du micro (optionnel)

Des fichiers de calibration pour l'ECM8000 sont disponibles gratuitement (recherche
"ECM8000 calibration file", par exemple chez Cross-Spectrum Labs). Dans les réglages
avancés, le bouton **Parcourir…** permet de choisir un fichier texte de type
`fréquence gain_dB` par ligne. Sans calibration, la mesure de délai reste valable :
la calibration corrige surtout le niveau en fréquence.

## Principe de mesure

1. Émission d'un **log-sweep** 20 Hz – 16 kHz (3 s) et enregistrement simultané.
2. **Déconvolution** du signal enregistré pour obtenir la réponse impulsionnelle de chaque voie.
3. Détection du **son direct** de chaque voie (têtes seules, puis SUB seuls).
4. **Filtrage dans la bande du croisement** (60–120 Hz pour un croisement à 90 Hz) et
   **corrélation croisée** des deux réponses : le retard retenu aligne les formes d'onde
   dans cette bande, donc les phases à 90 Hz. La détection du son direct lève l'ambiguïté
   de période (à 90 Hz, une période dure environ 11 ms).
5. Conversion du délai en **ms**, **cm** et **échantillons** (48/96 kHz) pour le DSP.

## Limites connues (prototype v0.2)

- Le cœur de calcul est **validé par tests sur signaux synthétiques** (délais retrouvés à
  ±0,2 ms près, avec filtres et bruit). **L'interface graphique et la capture audio doivent
  encore être validées sur votre PC et votre matériel** : les premiers essais réels peuvent
  demander des ajustements (choix des canaux, niveaux).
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

- `DEMARRER.bat` : installation automatique si nécessaire et lancement par double-clic
- `main.py` : point d'entrée graphique par défaut, mode terminal avec `--terminal`
- `gui.py` : interface graphique Tkinter et déroulé des mesures
- `sono_align/sweep.py` : génération du sweep et déconvolution
- `sono_align/dsp.py` : filtrage, détection du son direct, corrélation croisée, phase
- `sono_align/analysis.py` : calcul du délai à appliquer et mise en forme du résultat
- `sono_align/audio.py` : périphériques et lecture/enregistrement duplex via le CQ-20B
- `sono_align/calibration.py` : correction optionnelle de la réponse du micro
- `tests/` : tests du calcul sur signaux synthétiques
