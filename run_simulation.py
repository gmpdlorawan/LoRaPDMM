"""
Script principal pour exécuter les simulations GMPD
"""

import sys
import time
import json
from gmpd_network import (
    GMPDNetwork, HandoverType, MobilityModel, parse_mobility_model,
    CONTEXT_SIZE_MINIMAL_BYTES, CONTEXT_SIZE_STANDARD_BYTES, CONTEXT_SIZE_FULL_BYTES,
)
import simpy
import numpy as np
from typing import List, Dict


def run_single_simulation(num_nodes: int, duration: float = 600.0, 
                         num_runs: int = 5,
                         mobility_model: MobilityModel = MobilityModel.RANDOM_WAYPOINT,
                         baseline_centralized: bool = False,
                         context_size_bytes: int = CONTEXT_SIZE_STANDARD_BYTES) -> Dict:
    """Exécute une simulation avec plusieurs runs"""
    mobility_model = parse_mobility_model(mobility_model)
    
    print(f"\n{'='*60}")
    print(f"Simulation GMPD avec {num_nodes} nœuds")
    print(f"Mobilité: {mobility_model.value} | Baseline centralisé: {baseline_centralized}")
    print(f"Contexte: {context_size_bytes} octets | Durée: {duration}s, Runs: {num_runs}")
    print(f"{'='*60}")
    
    all_results = []
    all_latencies_total = []
    all_latencies = []
    all_pdrs = []
    
    for run in range(num_runs):
        print(f"\nRun {run + 1}/{num_runs}...", end=" ", flush=True)
        
        # Créer l'environnement de simulation
        env = simpy.Environment()
        
        # Créer le réseau
        network = GMPDNetwork(
            env,
            num_nodes=num_nodes,
            baseline_centralized=baseline_centralized,
            mobility_model=mobility_model,
            context_size_bytes=context_size_bytes,
        )
        
        # Lancer la simulation
        start_time = time.time()
        network.run_simulation(duration)
        elapsed_time = time.time() - start_time
        
        # Collecter les métriques
        metrics = network.get_metrics()
        all_results.append(metrics)
        all_latencies.append(metrics['avg_handover_latency_ms'])
        all_latencies_total.append(metrics['avg_handover_latency_total_ms'])
        all_pdrs.append(metrics['pdr_percent'])
        
        print(f"Terminé ({elapsed_time:.1f}s) - Latence totale: {metrics['avg_handover_latency_total_ms']:.2f}ms, "
              f"PDR: {metrics['pdr_percent']:.2f}%, "
              f"Collisions: {metrics['total_collisions']}, "
              f"Ctx HO: {metrics['avg_context_transfer_ms']:.2f}ms, "
              f"File CS: {metrics['avg_cs_queue_wait_ms']:.2f}ms, "
              f"Blocs GW: {metrics['gw_duty_cycle_blocks']}")
    
    # Calculer les moyennes
    avg_latency = np.mean(all_latencies)
    avg_latency_total = np.mean(all_latencies_total)
    std_latency = np.std(all_latencies)
    std_latency_total = np.std(all_latencies_total)
    avg_pdr = np.mean(all_pdrs)
    std_pdr = np.std(all_pdrs)
    
    result = {
        'num_nodes': num_nodes,
        'num_runs': num_runs,
        'mobility_model': mobility_model.value,
        'baseline_centralized': baseline_centralized,
        'context_size_bytes': context_size_bytes,
        'avg_handover_latency_ms': avg_latency,
        'avg_handover_latency_total_ms': avg_latency_total,
        'std_handover_latency_ms': std_latency,
        'std_handover_latency_total_ms': std_latency_total,
        'avg_pdr_percent': avg_pdr,
        'std_pdr_percent': std_pdr,
        'total_handovers': sum(r['total_handovers'] for r in all_results),
        'runs': all_results
    }
    
    print(f"\n{'='*60}")
    print(f"Résultats moyens ({num_runs} runs):")
    print(f"  Latence sim moyenne: {avg_latency:.2f} ± {std_latency:.2f} ms")
    print(f"  Latence totale moyenne: {avg_latency_total:.2f} ± {std_latency_total:.2f} ms")
    print(f"  (T_tot = T_sim + T_RX + T_ToA + T_prop, radio = {76.0:.0f} ms)")
    print(f"  PDR moyen: {avg_pdr:.2f} ± {std_pdr:.2f} %")
    print(f"  Total handovers: {result['total_handovers']}")
    print(f"{'='*60}")
    
    return result


def run_mobility_comparison(num_nodes: int = 20, duration: float = 600.0,
                            num_runs: int = 5) -> Dict:
    """Compare Random Waypoint et Gauss-Markov sur le même scénario."""
    comparison = {}
    for model in (MobilityModel.RANDOM_WAYPOINT, MobilityModel.GAUSS_MARKOV):
        comparison[model.value] = run_single_simulation(
            num_nodes, duration=duration, num_runs=num_runs, mobility_model=model
        )
    print(f"\n{'='*60}")
    print("COMPARAISON MOBILITÉ (latence totale moyenne)")
    print(f"{'='*60}")
    for model_name, res in comparison.items():
        print(f"  {model_name:20} : {res['avg_handover_latency_total_ms']:.2f} ms | "
              f"PDR {res['avg_pdr_percent']:.2f}% | HO {res['total_handovers']}")
    return comparison


def run_review_scenarios(duration: float = 300.0, num_runs: int = 2) -> Dict:
    """Campagnes de sensibilité pour répondre aux recommandations des évaluateurs."""
    results = {}
    
    print("\n" + "=" * 70)
    print("SCÉNARIOS REVIEWERS (sans validation expérimentale)")
    print("=" * 70)
    
    # 1. Densité + charge CS (GMPD vs centralisé)
    print("\n[1] Densité réseau et charge serveur central")
    for nodes in [20, 40, 80, 100]:
        for baseline, label in [(False, 'GMPD'), (True, 'LoRaWAN_DS-C')]:
            key = f"density_{label}_{nodes}nodes"
            results[key] = run_single_simulation(
                nodes, duration=duration, num_runs=num_runs,
                baseline_centralized=baseline,
                mobility_model=MobilityModel.GAUSS_MARKOV,
            )
    
    # 2. Taille du contexte
    print("\n[2] Sensibilité taille du contexte de session")
    for ctx, label in [
        (CONTEXT_SIZE_MINIMAL_BYTES, '128B'),
        (CONTEXT_SIZE_STANDARD_BYTES, '256B'),
        (CONTEXT_SIZE_FULL_BYTES, '512B'),
    ]:
        key = f"context_{label}"
        results[key] = run_single_simulation(
            40, duration=duration, num_runs=num_runs,
            context_size_bytes=ctx,
            mobility_model=MobilityModel.GAUSS_MARKOV,
        )
    
    # 3. Mobilité RWP vs Gauss-Markov
    print("\n[3] Modèles de mobilité")
    results['mobility'] = run_mobility_comparison(40, duration=duration, num_runs=num_runs)
    
    output_file = 'review_scenarios_results.json'
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nRésultats review sauvegardés: {output_file}")
    return results


def run_all_scenarios():
    """Exécute tous les scénarios de simulation"""
    
    scenarios = {
        'GMPD': [10, 20, 40, 80, 100],
        'LoRaWAN_DS': [10, 20, 40, 80, 100]  # Pour comparaison (même implémentation pour l'instant)
    }
    
    all_results = {}
    
    print("\n" + "="*60)
    print("SIMULATIONS GMPD - Tous les scénarios")
    print("="*60)
    
    # Simuler GMPD
    print("\n[GMPD]")
    gmpd_results = {}
    for num_nodes in scenarios['GMPD']:
        result = run_single_simulation(num_nodes, duration=600.0, num_runs=5)
        gmpd_results[num_nodes] = result
        all_results[f'GMPD_{num_nodes}nodes'] = result
    
    print("\n[LoRaWAN + DS-C (centralisé)]")
    lorawan_results = {}
    for num_nodes in scenarios['LoRaWAN_DS']:
        result = run_single_simulation(
            num_nodes, duration=600.0, num_runs=5, baseline_centralized=True
        )
        lorawan_results[num_nodes] = result
        all_results[f'LoRaWAN_DS_{num_nodes}nodes'] = result
    
    # Sauvegarder les résultats
    output_file = 'simulation_results.json'
    with open(output_file, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    
    print(f"\n{'='*60}")
    print(f"Résultats sauvegardés dans: {output_file}")
    print(f"{'='*60}")
    
    return all_results


def main():
    """Fonction principale"""
    
    if len(sys.argv) > 1:
        if sys.argv[1] == '--all':
            run_all_scenarios()
        elif sys.argv[1] == '--review-scenarios':
            num_runs = int(sys.argv[2]) if len(sys.argv) > 2 else 2
            run_review_scenarios(num_runs=num_runs)
        elif sys.argv[1] == '--compare-mobility':
            num_nodes = int(sys.argv[2]) if len(sys.argv) > 2 else 20
            num_runs = int(sys.argv[3]) if len(sys.argv) > 3 else 3
            run_mobility_comparison(num_nodes, num_runs=num_runs)
        else:
            try:
                num_nodes = int(sys.argv[1])
                num_runs = int(sys.argv[2]) if len(sys.argv) > 2 else 5
                mobility = parse_mobility_model(sys.argv[3]) if len(sys.argv) > 3 else MobilityModel.RANDOM_WAYPOINT
                run_single_simulation(num_nodes, duration=600.0, num_runs=num_runs, mobility_model=mobility)
            except ValueError as e:
                print(f"Erreur: {e}")
                print("Usage: python run_simulation.py [num_nodes] [num_runs] [mobility_model]")
                print("       mobility_model: random_waypoint | gauss_markov")
                print("   ou: python run_simulation.py --review-scenarios [num_runs]")
                print("   ou: python run_simulation.py --compare-mobility [num_nodes] [num_runs]")
                print("   ou: python run_simulation.py --all")
    else:
        # Mode interactif
        print("="*60)
        print("Simulation GMPD - Choix du scénario")
        print("="*60)
        print("\nScénarios disponibles:")
        print("  1. GMPD avec 10 nœuds")
        print("  2. GMPD avec 20 nœuds")
        print("  3. GMPD avec 40 nœuds")
        print("  4. GMPD avec 80 nœuds")
        print("  5. Tous les scénarios")
        print()
        
        choice = input("Votre choix (1-5): ").strip()
        
        scenarios = {
            '1': 10,
            '2': 20,
            '3': 40,
            '4': 80,
            '5': 'all'
        }
        
        if choice in scenarios:
            if scenarios[choice] == 'all':
                run_all_scenarios()
            else:
                run_single_simulation(scenarios[choice], duration=600.0, num_runs=5)
        else:
            print("Choix invalide!")


if __name__ == '__main__':
    main()
