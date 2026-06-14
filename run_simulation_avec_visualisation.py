"""
Script principal pour exécuter les simulations GMPD avec visualisation en temps réel
et génération automatique des graphiques à la fin
"""

import sys
import time
import json
from gmpd_network import GMPDNetwork, HandoverType
import simpy
import numpy as np
from typing import List, Dict
from visualisation_temps_reel import RealTimeVisualization
import matplotlib.pyplot as plt
from analyze_results import analyze_results, plot_results


def run_simulation_with_realtime_viz(num_nodes: int, duration: float = 600.0, 
                                     num_runs: int = 1, show_viz: bool = True) -> Dict:
    """Exécute une simulation avec visualisation en temps réel et génération de graphiques"""
    
    print(f"\n{'='*70}")
    print(f"Simulation GMPD avec {num_nodes} nœuds - Visualisation en Temps Réel")
    print(f"Durée: {duration}s, Runs: {num_runs}")
    print(f"{'='*70}\n")
    
    all_results = []
    all_latencies = []
    all_pdrs = []
    
    for run in range(num_runs):
        print(f"Run {run + 1}/{num_runs}...")
        
        # Créer l'environnement de simulation
        env = simpy.Environment()
        
        # Créer le réseau
        network = GMPDNetwork(env, num_nodes=num_nodes)
        
        if show_viz and run == 0:  # Afficher la visualisation seulement pour le premier run
            print("\n[INFO] Démarrage de la visualisation en temps réel...")
            print("La fenêtre de visualisation va s'ouvrir.")
            print("La simulation s'arrêtera automatiquement à la fin de la durée.\n")
            
            # Créer la visualisation avec la durée spécifiée
            viz = RealTimeVisualization(network, update_interval=0.5, duration=duration)
            
            # Démarrer les processus de simulation
            for ed in network.end_devices:
                env.process(ed.move())
                env.process(ed.transmit(network))
            
            # Lancer la visualisation
            try:
                viz.run_animation(duration=duration)
                # Vérifier que la simulation est complète
                if network.env.now < duration:
                    print(f"[INFO] Finalisation de la simulation...")
                    network.env.run(until=duration)
            except KeyboardInterrupt:
                print("\n[INFO] Visualisation interrompue par l'utilisateur")
                # Finaliser la simulation même en cas d'interruption
                if network.env.now < duration:
                    network.env.run(until=duration)
            except Exception as e:
                print(f"\n[ATTENTION] Erreur lors de la visualisation: {e}")
                print("Continuation de la simulation sans visualisation...")
                # Continuer la simulation normalement
                network.run_simulation(duration)
        else:
            # Simulation sans visualisation (runs suivants)
            network.run_simulation(duration)
        
        # Collecter les métriques
        metrics = network.get_metrics()
        all_results.append(metrics)
        all_latencies.append(metrics['avg_handover_latency_ms'])
        all_pdrs.append(metrics['pdr_percent'])
        
        # Afficher les nouvelles métriques
        energy = metrics.get('avg_energy_per_node_mj', 0)
        throughput = metrics.get('throughput_bytes_per_sec', 0)
        ho_success = metrics.get('handover_success_rate_percent', 0)
        
        print(f"  Terminé - Latence: {metrics['avg_handover_latency_ms']:.2f}ms, "
              f"PDR: {metrics['pdr_percent']:.2f}%, Énergie: {energy:.2f}mJ, "
              f"Throughput: {throughput:.1f}B/s, Succès HO: {ho_success:.1f}%")
    
    # Calculer les moyennes
    avg_latency = np.mean(all_latencies)
    std_latency = np.std(all_latencies)
    avg_pdr = np.mean(all_pdrs)
    std_pdr = np.std(all_pdrs)
    
    result = {
        'num_nodes': num_nodes,
        'num_runs': num_runs,
        'avg_handover_latency_ms': avg_latency,
        'std_handover_latency_ms': std_latency,
        'avg_pdr_percent': avg_pdr,
        'std_pdr_percent': std_pdr,
        'total_handovers': sum(r['total_handovers'] for r in all_results),
        'runs': all_results
    }
    
    print(f"\n{'='*70}")
    print(f"Résultats moyens ({num_runs} runs):")
    print(f"  Latence moyenne: {avg_latency:.2f} ± {std_latency:.2f} ms")
    print(f"  PDR moyen: {avg_pdr:.2f} ± {std_pdr:.2f} %")
    print(f"  Total handovers: {result['total_handovers']}")
    print(f"{'='*70}\n")
    
    return result


def run_all_scenarios_with_viz():
    """Exécute tous les scénarios avec visualisation"""
    
    scenarios = {
            'GMPD': [10, 20, 40, 80, 100],
            'LoRaWAN_DS': [10, 20, 40, 80, 100]
        }
    
    all_results = {}
    
    print("\n" + "="*70)
    print("SIMULATIONS GMPD - Tous les scénarios avec visualisation")
    print("="*70)
    
    # Simuler GMPD
    print("\n[GMPD]")
    gmpd_results = {}
    for i, num_nodes in enumerate(scenarios['GMPD']):
        # Afficher la visualisation seulement pour le premier scénario
        show_viz = (i == 0)
        result = run_simulation_with_realtime_viz(
            num_nodes, duration=600.0, num_runs=5, show_viz=show_viz
        )
        gmpd_results[num_nodes] = result
        all_results[f'GMPD_{num_nodes}nodes'] = result
    
    # Simuler LoRaWAN+DS
    print("\n[LoRaWAN + DS]")
    lorawan_results = {}
    for num_nodes in scenarios['LoRaWAN_DS']:
        result = run_simulation_with_realtime_viz(
            num_nodes, duration=600.0, num_runs=5, show_viz=False
        )
        lorawan_results[num_nodes] = result
        all_results[f'LoRaWAN_DS_{num_nodes}nodes'] = result
    
    # Sauvegarder les résultats
    output_file = 'simulation_results.json'
    with open(output_file, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    
    print(f"\n{'='*70}")
    print(f"Résultats sauvegardés dans: {output_file}")
    print(f"{'='*70}\n")
    
    # Générer automatiquement les graphiques
    print("[INFO] Génération automatique des graphiques...")
    try:
        from analyze_results import analyze_results, plot_results
        analysis = analyze_results(all_results)
        plot_results(analysis)
        print("[OK] Graphiques générés dans results/")
    except Exception as e:
        print(f"[ERREUR] Échec génération graphiques: {e}")
    
    return all_results


def main():
    """Fonction principale"""
    
    if len(sys.argv) > 1:
        if sys.argv[1] == '--all':
            # Tous les scénarios avec visualisation
            results = run_all_scenarios_with_viz()
            
            # Générer les graphiques finaux
            print("\n[INFO] Génération des graphiques finaux...")
            try:
                from analyze_results import analyze_results, plot_results
                analysis = analyze_results(results)
                plot_results(analysis)
                print("[OK] Graphiques générés dans results/")
            except Exception as e:
                print(f"[ERREUR] Échec: {e}")
        else:
            try:
                num_nodes = int(sys.argv[1])
                num_runs = int(sys.argv[2]) if len(sys.argv) > 2 else 1
                duration = float(sys.argv[3]) if len(sys.argv) > 3 else 600.0
                show_viz = sys.argv[4].lower() == 'true' if len(sys.argv) > 4 else True
                
                # Lancer avec visualisation (par défaut activée pour les petits scénarios)
                if num_nodes <= 20:
                    show_viz = True
                else:
                    show_viz = False
                
                result = run_simulation_with_realtime_viz(
                    num_nodes, duration=duration, num_runs=num_runs, show_viz=show_viz
                )
                
                # Sauvegarder le résultat
                output_file = f'simulation_results_{num_nodes}nodes.json'
                with open(output_file, 'w') as f:
                    json.dump({f'GMPD_{num_nodes}nodes': result}, f, indent=2, default=str)
                
                # Générer les graphiques automatiquement
                print("\n" + "="*70)
                print("[INFO] Génération automatique des graphiques...")
                print("="*70)
                try:
                    from analyze_results import analyze_results, plot_results
                    results = {f'GMPD_{num_nodes}nodes': result}
                    analysis = analyze_results(results)
                    plot_results(analysis)
                    print("[OK] Graphiques générés automatiquement dans results/")
                    print("="*70 + "\n")
                except Exception as e:
                    print(f"[ERREUR] Échec génération graphiques: {e}")
                    print("="*70 + "\n")
                    
            except ValueError:
                print("Usage: python run_simulation_avec_visualisation.py [num_nodes] [num_runs] [duration]")
                print("   ou: python run_simulation_avec_visualisation.py --all")
    else:
        # Mode interactif
        print("="*70)
        print("Simulation GMPD - Choix du scénario avec visualisation")
        print("="*70)
        print("\nScénarios disponibles:")
        print("  1. Test rapide (10 nœuds, 1 run, 60s) - avec visualisation")
        print("  2. Simulation standard (10 nœuds, 5 runs, 600s) - avec visualisation")
        print("  3. Simulation complète (20 nœuds, 5 runs, 600s)")
        print("  4. Simulation complète (40 nœuds, 5 runs, 600s)")
        print("  5. Simulation complète (80 nœuds, 5 runs, 600s)")
        print("  6. Simulation complète (100 nœuds, 5 runs, 600s)")
        print("  7. Tous les scénarios (10, 20, 40, 80, 100 nœuds)")
        print()
        
        choice = input("Votre choix (1-7): ").strip()
        
        scenarios = {
            '1': (10, 1, 60.0, True),
            '2': (10, 5, 600.0, True),
            '3': (20, 5, 600.0, True),
            '4': (40, 5, 600.0, False),
            '5': (80, 5, 600.0, False),
            '6': (100, 5, 600.0, False),
            '7': 'all'
        }
        
        if choice in scenarios:
            if scenarios[choice] == 'all':
                run_all_scenarios_with_viz()
            else:
                num_nodes, num_runs, duration, show_viz = scenarios[choice]
                result = run_simulation_with_realtime_viz(
                    num_nodes, duration=duration, num_runs=num_runs, show_viz=show_viz
                )
                
                # Sauvegarder et générer graphiques automatiquement
                output_file = f'simulation_results_{num_nodes}nodes.json'
                with open(output_file, 'w') as f:
                    json.dump({f'GMPD_{num_nodes}nodes': result}, f, indent=2, default=str)
                
                print("\n" + "="*70)
                print("[INFO] Génération automatique des graphiques...")
                print("="*70)
                try:
                    from analyze_results import analyze_results, plot_results
                    results = {f'GMPD_{num_nodes}nodes': result}
                    analysis = analyze_results(results)
                    plot_results(analysis)
                    print("[OK] Graphiques générés automatiquement dans results/")
                    print("="*70 + "\n")
                except Exception as e:
                    print(f"[ERREUR] Échec génération graphiques: {e}")
                    print("="*70 + "\n")
        else:
            print("Choix invalide!")


if __name__ == '__main__':
    main()
