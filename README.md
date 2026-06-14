# Simulation GMPD

Simulation **GMPD** (Gestion de Mobilité Partiellement Distribuée) pour réseaux LoRaWAN, implémentée en Python avec **SimPy**.

### Composants simulés

- **ED** (End Devices) : nœuds IoT mobiles (Random Waypoint)
- **GW** : passerelles
- **NS** : Network Servers (routage)
- **DS** : Distribution Servers (handover intra-zone)
- **CS** : Central Server (handover inter-zone)

Métriques principales : latence de handover (Lh) et taux de livraison des paquets (PDR).

## Installation

1. **Cloner le dépôt (GitHub)**

```bash
git clone https://github.com/gmpdlorawan/GMPD_LORAWAN.git
cd GMPD_LORAWAN
```

2. **Installer Python et pip**

- Télécharger Python 3.7+ depuis le site officiel et cocher **« Add Python to PATH »** à l’installation.
- Vérifier l’installation :

```bash
python --version
pip --version
```

3. **(Optionnel) Créer un environnement virtuel**

```bash
python -m venv venv
venv\Scripts\activate   # Windows
```

4. **Installer les dépendances du projet**

```bash
pip install -r requirements.txt
```

---

## Lancer la simulation

**Recommandé** : double-cliquer sur **`lancer_interface.bat`** (interface graphique), ou sur `lancer.bat` puis option 11.

En ligne de commande :

```bash
python interface_simulation.py          # Interface graphique
python run_simulation.py 10             # 10 nœuds, 5 runs
python run_simulation.py 20 10          # 20 nœuds, 10 runs
python run_simulation.py --all          # Tous les scénarios


## Résultats

Les graphiques sont générés dans `results/`. Pour régénérer à partir d’un fichier de résultats :

```bash
python analyze_results.py simulation_results.json
```

Fichiers produits : `results/handover_latency.png`, `results/pdr.png`, `results/improvements.png`.


## Fichiers principaux

`lancer_interface.bat` :  Lanceur principal (interface graphique)
`lancer.bat` | Menu complet (scénarios 1–11, interfaces) |
`gmpd_network.py` | Réseau GMPD (ED, GW, NS, DS, CS) |
`run_simulation.py` | Simulation en ligne de commande |
`run_simulation_avec_visualisation.py` | Simulation + visualisation temps réel |
`interface_simulation.py` | Interface graphique (tkinter) |
`analyze_results.py` | Génération des graphiques à partir des résultats |
