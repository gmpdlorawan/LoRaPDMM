"""
Script de test pour vérifier l'installation des dépendances
"""

import sys

def test_imports():
    """Teste l'importation des modules requis"""
    modules = {
        'simpy': 'SimPy (simulation événementielle)',
        'numpy': 'NumPy (calculs numériques)',
        'matplotlib': 'Matplotlib (visualisation)',
        'scipy': 'SciPy (outils scientifiques)',
        'pandas': 'Pandas (analyse de données)'
    }
    
    print("="*60)
    print("Vérification des dépendances Python")
    print("="*60)
    print()
    
    missing = []
    for module, description in modules.items():
        try:
            __import__(module)
            print(f"[OK] {module:15} - {description}")
        except ImportError:
            print(f"[MANQUANT] {module:15} - {description}")
            missing.append(module)
    
    print()
    print("="*60)
    
    if missing:
        print("ERREUR: Modules manquants détectés!")
        print()
        print("Pour installer les dépendances, exécutez:")
        print("  pip install " + " ".join(missing))
        print()
        print("Ou utilisez le script d'installation:")
        print("  .\\install.ps1  (PowerShell)")
        print("  install.bat     (CMD)")
        return False
    else:
        print("SUCCÈS: Toutes les dépendances sont installées!")
        print()
        print("Vous pouvez maintenant lancer la simulation:")
        print("  python run_simulation.py 10")
        return True

if __name__ == '__main__':
    success = test_imports()
    sys.exit(0 if success else 1)
