@echo off
chcp 65001 >nul 2>&1
echo ========================================
echo Simulation GMPD - Lancement Automatique
echo ========================================
echo.

REM Changer vers le repertoire du script
cd /d "%~dp0"
if errorlevel 1 (
    echo [ERREUR] Impossible de changer de repertoire
    pause
    exit /b 1
)

REM Verifier Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou pas dans le PATH
    echo.
    echo Veuillez installer Python depuis https://www.python.org/
    echo et l'ajouter au PATH systeme.
    echo.
    pause
    exit /b 1
)

REM Afficher la version de Python
python --version
echo.

echo [1] Verification des dependances...
echo.

REM Verifier que le fichier existe
if not exist "test_installation.py" (
    echo [ERREUR] Fichier test_installation.py introuvable!
    echo Assurez-vous d'etre dans le bon repertoire.
    pause
    exit /b 1
)

python test_installation.py
if errorlevel 1 (
    echo.
    echo [ATTENTION] Certaines dependances manquent!
    echo.
    set /p install="Voulez-vous les installer maintenant? (O/N): "
    if /i "%install%"=="O" (
        echo.
        echo Installation des dependances...
        echo Cela peut prendre quelques minutes...
        python -m pip install simpy numpy matplotlib scipy pandas
        if errorlevel 1 (
            echo [ERREUR] Echec de l'installation
            pause
            exit /b 1
        )
        echo [OK] Dependances installees
        echo.
    ) else (
        echo.
        echo Installation annulee. Installez manuellement avec:
        echo   pip install simpy scipy pandas
        echo.
        pause
        exit /b 1
    )
)

echo.
echo [2] Choix du scenario
echo.
echo Scenarios disponibles:
echo   1. Test rapide (10 noeuds, 1 run, 60s) - AVEC VISUALISATION TEMPS REEL
echo   2. Simulation standard (10 noeuds, 5 runs, 600s) - AVEC VISUALISATION
echo   3. Simulation complete (20 noeuds, 5 runs, 600s) - AVEC VISUALISATION
echo   4. Simulation complete (40 noeuds, 5 runs, 600s) - SANS VISUALISATION
echo   5. Simulation complete (80 noeuds, 5 runs, 600s) - SANS VISUALISATION
echo   6. Simulation complete (100 noeuds, 5 runs, 600s) - SANS VISUALISATION
echo   7. TOUS les scenarios (10, 20, 40, 80, 100 noeuds) - VISUALISATION sur premier
echo   8. Mode interactif
echo   9. Interface 100%% matplotlib (une fenetre, tout en matplotlib)
echo  10. Interface graphique (tkinter, onglets Parametres / Topologie / Metriques / Comparaison)
echo.
echo NOTE: La visualisation en temps reel s'affiche pendant la simulation
echo       et les graphiques sont generes automatiquement a la fin!
echo.
set /p choice="Votre choix (1-10): "

if "%choice%"=="1" (
    echo.
    echo [4] Lancement: Test rapide (10 noeuds, 1 run, 60s)
    echo [INFO] Visualisation en temps reel activee
    echo.
    if not exist "run_simulation_avec_visualisation.py" (
        echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
        pause
        exit /b 1
    )
    python run_simulation_avec_visualisation.py 10 1 60
) else if "%choice%"=="2" (
    echo.
    echo [4] Lancement: Simulation standard (10 noeuds, 5 runs, 600s)
    echo [INFO] Visualisation en temps reel activee
    echo.
    if not exist "run_simulation_avec_visualisation.py" (
        echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
        pause
        exit /b 1
    )
    python run_simulation_avec_visualisation.py 10 5 600
) else if "%choice%"=="3" (
    echo.
    echo [4] Lancement: Simulation complete (20 noeuds, 5 runs, 600s)
    echo [INFO] Visualisation en temps reel activee
    echo.
    if not exist "run_simulation_avec_visualisation.py" (
        echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
        pause
        exit /b 1
    )
    python run_simulation_avec_visualisation.py 20 5 600
) else if "%choice%"=="4" (
    echo.
    echo [4] Lancement: Simulation complete (40 noeuds, 5 runs, 600s)
    echo [INFO] Visualisation desactivee pour performance
    echo.
    if not exist "run_simulation_avec_visualisation.py" (
        echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
        pause
        exit /b 1
    )
    python run_simulation_avec_visualisation.py 40 5 600
) else if "%choice%"=="5" (
    echo.
    echo [4] Lancement: Simulation complete (80 noeuds, 5 runs, 600s)
    echo [INFO] Visualisation desactivee pour performance
    echo.
    if not exist "run_simulation_avec_visualisation.py" (
        echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
        pause
        exit /b 1
    )
    python run_simulation_avec_visualisation.py 80 5 600
) else if "%choice%"=="6" (
    echo.
    echo [4] Lancement: Simulation complete (100 noeuds, 5 runs, 600s)
    echo [INFO] Visualisation desactivee pour performance
    echo.
    if not exist "run_simulation_avec_visualisation.py" (
        echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
        pause
        exit /b 1
    )
    python run_simulation_avec_visualisation.py 100 5 600
) else if "%choice%"=="7" (
    echo.
    echo [4] Lancement: TOUS les scenarios (10, 20, 40, 80, 100 noeuds)
    echo ATTENTION: Cela peut prendre 1-2 heures!
    echo [INFO] Visualisation en temps reel sur le premier scenario
    echo.
    set /p confirm="Confirmer? (O/N): "
    if /i "%confirm%"=="O" (
        if not exist "run_simulation_avec_visualisation.py" (
            echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
            pause
            exit /b 1
        )
        python run_simulation_avec_visualisation.py --all
    ) else (
        echo Annule.
        pause
        exit /b 0
    )
) else if "%choice%"=="8" (
    echo.
    echo [4] Lancement: Mode interactif
    echo.
    if not exist "run_simulation_avec_visualisation.py" (
        echo [ERREUR] Fichier run_simulation_avec_visualisation.py introuvable!
        pause
        exit /b 1
    )
    python run_simulation_avec_visualisation.py
) else if "%choice%"=="9" (
    echo.
    echo [4] Lancement: Interface 100%% matplotlib
    echo.
    if not exist "interface_matplotlib.py" (
        echo [ERREUR] Fichier interface_matplotlib.py introuvable!
        pause
        exit /b 1
    )
    python interface_matplotlib.py
    echo.
    pause
    exit /b 0
) else if "%choice%"=="10" (
    echo.
    echo [4] Lancement: Interface graphique (tkinter)
    echo.
    if not exist "interface_simulation.py" (
        echo [ERREUR] Fichier interface_simulation.py introuvable!
        pause
        exit /b 1
    )
    python interface_simulation.py
    if errorlevel 1 (
        echo.
        echo [ERREUR] L'interface a quitte avec une erreur. Verifiez les messages ci-dessus.
        pause
        exit /b 1
    )
    echo [OK] Interface fermee
    echo.
    pause
    exit /b 0
) else (
    echo.
    echo [ERREUR] Choix invalide!
    pause
    exit /b 1
)

if errorlevel 1 (
    echo.
    echo [ERREUR] La simulation a echoue!
    pause
    exit /b 1
)

echo.
echo ========================================
echo [4] Simulation terminee avec succes!
echo ========================================
echo.

REM Les graphiques sont deja generes automatiquement
REM Mais on peut les regenerer si necessaire
if exist "simulation_results.json" (
    echo [OK] Resultats sauvegardes: simulation_results.json
    echo [OK] Graphiques deja generes automatiquement dans results/
    echo.
    echo Graphiques disponibles:
    if exist "results\handover_latency.png" (
        echo   - handover_latency.png
    )
    if exist "results\pdr.png" (
        echo   - pdr.png
    )
    if exist "results\improvements.png" (
        echo   - improvements.png
    )
    echo.
    set /p open="Voulez-vous ouvrir le dossier results/? (O/N): "
    if /i "%open%"=="O" (
        start results
    )
) else (
    REM Chercher d'autres fichiers de resultats
    for %%f in (simulation_results_*.json) do (
        if exist "%%f" (
            echo [OK] Resultats trouves: %%f
            echo [INFO] Generation des graphiques...
            python analyze_results.py %%f
            goto :results_found
        )
    )
    echo [INFO] Aucun resultat trouve (simulation peut-etre annulee)
    :results_found
)

echo.
echo ========================================
echo Termine!
echo ========================================
echo.
pause
