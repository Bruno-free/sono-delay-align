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

## Aperçu du montage Raspberry proposé

Ce mockup montre l’encombrement et les connexions envisagés pour un boîtier de mesure
autonome sur secteur. Le Raspberry Pi peut être placé derrière l’écran avec un support
adapté, ou dans un boîtier ventilé à côté. **La compatibilité USB du CQ-20B sous
Raspberry Pi OS reste à valider.**

![Mockup du set Raspberry Pi, face et arrière](docs/raspberry-pi-mockup.png)

[Version vectorielle du mockup](docs/raspberry-pi-mockup.svg)

## Récupérer le programme (sans Git)

1. Sur la page du dépôt ou de la branche contenant le programme, cliquer sur le bouton
   vert **Code** puis **Download ZIP**. Si le code est encore dans une pull request,
   ouvrir d'abord la branche indiquée dans cette PR.
2. Décompresser le ZIP dans un dossier, par exemple `Documents\sono-delay-align`.

## Installation et lancement sous Windows

1. Installer **Python 3.11 ou plus récent** depuis
   [python.org](https://www.python.org/downloads/windows/). Pendant l'installation,
   **cocher la case "Add python.exe to PATH"** et laisser l'option Tcl/Tk cochée.
2. Installer le **Windows ASIO/WDM Driver** officiel depuis les
   [ressources du CQ-20B](https://www.allen-heath.com/hardware/cq/cq-20b/resources/), puis
   redémarrer Windows. Ce pilote est nécessaire pour exploiter correctement le multicanal.
3. Dans le dossier décompressé, **double-cliquer sur `DEMARRER.bat`**.
4. Le lanceur vérifie et installe automatiquement les dépendances. Une connexion Internet
   est donc utile pour ce premier lancement.
5. La fenêtre **Alignement têtes + SUB** s'ouvre.

Si le double-clic ne fonctionne pas, ouvrir le dossier, taper `cmd` dans la barre
d'adresse, puis successivement :

```
py -m pip install -r requirements.txt
py main.py
```

## Câblage pour la mesure

- ECM8000 sur une **entrée XLR du CQ-20B**, avec le **48 V enclenché**.
- CQ-20B relié au PC en **USB** (il sert à la fois à émettre le sweep et à enregistrer le micro).
- Les sorties master des canaux A et B (L/R) attaquent le split habituel (ampli SUB + têtes).
- **Baisser le volume avant la première mesure**, puis monter progressivement : le sweep est
  généré à **−14 dBFS** pour limiter le risque de saturation, mais reste un signal de mesure puissant.

## Utilisation de l'interface graphique

1. Dans **Micro (entrée)** et **Sono (sortie)**, sélectionner le CQ-20B. Cliquer sur
   **Actualiser** s'il n'apparaît pas. Les listes affichent le pilote Windows et le nombre
   de canaux ; le programme choisit automatiquement la ligne CQ-20B avec le plus de canaux,
   en privilégiant **ASIO** à nombre de canaux égal. Pour une mesure multicanal, les deux
   lignes doivent utiliser le même pilote et afficher **24 entrées / 24 sorties**.
2. Choisir le **canal à régler** : Canal B, puis Canal A après avoir terminé le premier.
   **Correspondance :** Canal B = sortie L et Canal A = sortie R ; seul le libellé change, pas le routage.
3. Ouvrir **les réglages avancés** pour vérifier les valeurs par défaut :
   - croisement : **90 Hz** ;
   - échantillonnage : **48000 Hz** ;
   - canal micro : **1** ;
   - sortie canal B : **1**, sortie canal A : **2**.

   Avec le CQ-20B en **Multitrack**, un micro branché sur l'entrée physique **8** et le canal
   stéréo USB dédié, utiliser : canal micro **8**, sortie canal B **21**, sortie canal A **22**.
4. Placer le micro **au point d'écoute**, à hauteur d'oreille, loin des murs si possible.
5. **Éteindre les SUB** et laisser les têtes allumées, puis cliquer sur
   **« 1. Mesurer les têtes »**. Attendre environ 5 secondes sans changer les réglages.
   Avec ASIO sous Windows, la fenêtre peut rester figée pendant cette mesure : c'est normal,
   il ne faut pas la fermer.
6. **Éteindre les têtes et allumer les SUB**, puis cliquer sur **« 2. Mesurer les SUB »**.
7. Cliquer sur **« 3. Calculer le délai »**. Le résultat s'affiche clairement, par exemple :

   ```
   Retarder les TÊTES de 2,23 ms

   Équivalents : 76 cm | 107 échantillons à 48 kHz | 214 à 96 kHz
   Phase à 90 Hz : avant 72°, après correction 3°
   Qualité de la corrélation : 87 %
   ```

8. **Reporter le délai dans le DSP** de l'ampli ou des têtes concernées, puis choisir
   l'autre canal et recommencer.
9. Après avoir reporté les délais, **refaire les mesures** : le délai restant doit être
   proche de 0 ms et la phase après correction proche de 0°.

Un fichier `rapport_alignement.json` est enregistré dans le dossier du programme après
chaque calcul. Les délais sont affichés avec deux décimales, compatibles avec le réglage
au **0,01 ms** des DSP CVR.

### Vérification de polarité des SUB

Le bouton **« 4. Vérifier la polarité des SUB… »** ouvre un assistant qui compare deux
mesures combinées : **Normal (0°)** puis **Invert (180°)**. Il ne faut ni déplacer le micro,
ni changer le délai ou le gain entre ces deux mesures.

Deux tests sont disponibles :

- **Tête + SUB du canal** : allumer les têtes et le SUB du canal choisi. Commencer avec le
  SUB en **Normal**, mesurer, passer ce SUB sur **Invert**, puis mesurer à nouveau.
- **SUB Canal B + SUB Canal A** : éteindre les têtes et allumer les deux SUB. Commencer avec
  les deux en **Normal**, mesurer, passer **uniquement le SUB Canal A** sur **Invert**, puis
  mesurer à nouveau. Le sweep est alors envoyé simultanément sur les sorties des canaux A et B (L/R).

Le programme compare le niveau relatif dans la bande du croisement. Le réglage qui produit
le niveau le plus élevé est recommandé, car une opposition de phase provoque une annulation.
Si l’écart est inférieur à **1 dB**, le résultat est indiqué comme **non concluant** plutôt
que de donner une fausse certitude. Après tout changement de polarité, refaire les mesures
têtes/SUB et le calcul du délai. Répéter le test à plusieurs positions dans la salle.

Les filtres FIR des DSP ne sont pas utilisés par cette version : le contrôle porte sur la
polarité et le délai, pas encore sur une correction de phase par FIR.

### Comparaison des têtes entre elles

Le bouton **« 5. Comparer les canaux A / B (SUB éteints) »** compare les deux mesures de têtes
déjà enregistrées, sans utiliser les SUB :

1. Placer le micro au centre de la zone d’écoute et **éteindre les SUB**.
2. Choisir **Canal B** et cliquer sur **« 1. Mesurer les têtes »**, sans mesurer les SUB.
3. Choisir **Canal A** et refaire **« 1. Mesurer les têtes »**.
4. Cliquer sur **« 5. Comparer les canaux A / B »**. Le programme désigne la tête à retarder.

Cette comparaison utilise la bande **300 Hz–5 kHz** et affiche la phase à **1 kHz**, adaptée aux
têtes. Après avoir appliqué le délai indiqué dans le DSP, refaire les deux mesures pour vérifier
que l’écart restant est proche de zéro. Ce réglage peut précéder le calage commun de SUB mono.

### Assistant optionnel « 4 enceintes »

Le bouton **« 6. Assistant 4 enceintes… »** ouvre un protocole indépendant, sans modifier le
calage tête + SUB ni la comparaison des têtes. Il guide quatre mesures dans l'ordre :

1. **Tête Canal B** avec la **Sortie canal B** ;
2. **Tête Canal A** avec la **Sortie canal A** ;
3. **SUB Canal B** avec la **Sortie canal B** ;
4. **SUB Canal A** avec la **Sortie canal A**.

Une seule enceinte doit jouer à la fois. Avec des SUB recevant le même signal mono, couper
physiquement celui qui n'est pas mesuré. Le routage de la console doit permettre à chaque canal
A/B de faire jouer l'enceinte indiquée.

Le bouton **« 5. Calculer tous les délais »** de l'assistant prend automatiquement **l'enceinte
dont le son direct arrive en dernier** comme référence à **0 ms**. Il affiche ensuite un délai
positif pour chaque autre enceinte. Après avoir reporté ces valeurs dans les DSP indépendants,
cliquer sur **« Nouvelle série de mesures »** pour vérifier que les écarts restants sont proches
de zéro.

Ce calcul aligne les temps d'arrivée au point de mesure. Le mode tête + SUB reste disponible pour
affiner et vérifier la phase à la fréquence de croisement.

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

## Limites connues (prototype v0.3)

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
- Le test de polarité compare deux mesures au **même point d’écoute**. Il détecte une
  annulation dans la bande analysée, mais ne garantit pas une phase correcte dans toute
  la salle ni à toutes les fréquences.

## Tests

```
py -m pip install pytest
py -m pytest tests/
```

## Structure

- `DEMARRER.bat` : installation automatique si nécessaire et lancement par double-clic
- `main.py` : point d'entrée graphique par défaut, mode terminal avec `--terminal`
- `gui.py` : interface graphique Tkinter et déroulé des mesures
- `polarity_gui.py` : assistant de comparaison Normal/Invert pour les SUB
- `speaker_gui.py` : assistant optionnel de mesure et de délai pour quatre enceintes
- `sono_align/capture.py` : capture et déconvolution communes aux interfaces
- `sono_align/sweep.py` : génération du sweep et déconvolution
- `sono_align/dsp.py` : filtrage, détection du son direct, corrélation croisée, phase
- `sono_align/analysis.py` : calcul des délais, comparaisons et alignement multi-enceintes
- `sono_align/audio.py` : périphériques et lecture/enregistrement duplex sur une ou plusieurs sorties
- `sono_align/calibration.py` : correction optionnelle de la réponse du micro
- `tests/` : tests du calcul et de la capture sur signaux synthétiques
