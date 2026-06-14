"""
Analyse et visualisation des résultats de simulation GMPD
"""

import json
import numpy as np
import matplotlib.pyplot as plt
from typing import Dict, List
import os


def load_results(filename: str = 'simulation_results.json') -> Dict:
    """Charge les résultats depuis un fichier JSON"""
    if not os.path.exists(filename):
        print(f"Fichier {filename} non trouvé!")
        return {}
    
    with open(filename, 'r') as f:
        return json.load(f)


def analyze_results(results: Dict) -> Dict:
    """Analyse les résultats et calcule les statistiques"""
    
    # Séparer GMPD et LoRaWAN+DS
    gmpd_results = {}
    lorawan_results = {}
    
    for key, value in results.items():
        if key.startswith('GMPD_'):
            num_nodes = int(key.split('_')[1].replace('nodes', ''))
            gmpd_results[num_nodes] = value
        elif key.startswith('LoRaWAN_DS_'):
            num_nodes = int(key.split('_')[2].replace('nodes', ''))
            lorawan_results[num_nodes] = value
    
    # Extraire les métriques
    node_counts = sorted(set(list(gmpd_results.keys()) + list(lorawan_results.keys())))
    
    gmpd_latencies = []
    gmpd_latencies_total = []
    gmpd_pdrs = []
    lorawan_latencies = []
    lorawan_latencies_total = []
    lorawan_pdrs = []
    
    for nodes in node_counts:
        if nodes in gmpd_results:
            gmpd_latencies.append(gmpd_results[nodes]['avg_handover_latency_ms'])
            gmpd_latencies_total.append(
                gmpd_results[nodes].get(
                    'avg_handover_latency_total_ms',
                    gmpd_results[nodes]['avg_handover_latency_ms'],
                )
            )
            gmpd_pdrs.append(gmpd_results[nodes]['avg_pdr_percent'])
        else:
            gmpd_latencies.append(0)
            gmpd_latencies_total.append(0)
            gmpd_pdrs.append(0)
        
        if nodes in lorawan_results:
            lorawan_latencies.append(lorawan_results[nodes]['avg_handover_latency_ms'])
            lorawan_latencies_total.append(
                lorawan_results[nodes].get(
                    'avg_handover_latency_total_ms',
                    lorawan_results[nodes]['avg_handover_latency_ms'],
                )
            )
            lorawan_pdrs.append(lorawan_results[nodes]['avg_pdr_percent'])
        else:
            lorawan_latencies.append(0)
            lorawan_latencies_total.append(0)
            lorawan_pdrs.append(0)
    
    # Extraire les nouvelles métriques
    gmpd_energy = []
    gmpd_throughput = []
    gmpd_ho_success = []
    gmpd_jitter = []
    lorawan_energy = []
    lorawan_throughput = []
    lorawan_ho_success = []
    lorawan_jitter = []
    
    for nodes in node_counts:
        if nodes in gmpd_results:
            gmpd_energy.append(gmpd_results[nodes].get('avg_energy_per_node_mj', 0))
            gmpd_throughput.append(gmpd_results[nodes].get('throughput_bytes_per_sec', 0))
            gmpd_ho_success.append(gmpd_results[nodes].get('handover_success_rate_percent', 0))
            gmpd_jitter.append(gmpd_results[nodes].get('jitter_ms', 0))
        else:
            gmpd_energy.append(0)
            gmpd_throughput.append(0)
            gmpd_ho_success.append(0)
            gmpd_jitter.append(0)
        
        if nodes in lorawan_results:
            lorawan_energy.append(lorawan_results[nodes].get('avg_energy_per_node_mj', 0))
            lorawan_throughput.append(lorawan_results[nodes].get('throughput_bytes_per_sec', 0))
            lorawan_ho_success.append(lorawan_results[nodes].get('handover_success_rate_percent', 0))
            lorawan_jitter.append(lorawan_results[nodes].get('jitter_ms', 0))
        else:
            lorawan_energy.append(0)
            lorawan_throughput.append(0)
            lorawan_ho_success.append(0)
            lorawan_jitter.append(0)
    
    return {
        'node_counts': node_counts,
        'gmpd_latency': gmpd_latencies,
        'gmpd_latency_total': gmpd_latencies_total,
        'gmpd_pdr': gmpd_pdrs,
        'gmpd_energy': gmpd_energy,
        'gmpd_throughput': gmpd_throughput,
        'gmpd_ho_success': gmpd_ho_success,
        'gmpd_jitter': gmpd_jitter,
        'lorawan_latency': lorawan_latencies,
        'lorawan_latency_total': lorawan_latencies_total,
        'lorawan_pdr': lorawan_pdrs,
        'lorawan_energy': lorawan_energy,
        'lorawan_throughput': lorawan_throughput,
        'lorawan_ho_success': lorawan_ho_success,
        'lorawan_jitter': lorawan_jitter
    }


def plot_results(analysis: Dict, output_dir: str = 'results'):
    """Génère les graphiques des résultats"""
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    node_counts = analysis['node_counts']
    
    # Figure 1: Latence de handover
    plt.figure(figsize=(10, 6))
    plt.plot(node_counts, analysis['gmpd_latency'], 'o-', 
             label='GMPD', linewidth=2, markersize=8, color='#2E86AB')
    plt.plot(node_counts, analysis['lorawan_latency'], 's-', 
             label='LoRaWAN + DS', linewidth=2, markersize=8, color='#A23B72')
    
    plt.xlabel('Nombre de nœuds', fontsize=12, fontweight='bold')
    plt.ylabel('Latence moyenne de handover (ms)', fontsize=12, fontweight='bold')
    plt.title('Latence moyenne de handover par nœud', fontsize=14, fontweight='bold')
    plt.legend(fontsize=11, loc='best')
    plt.grid(True, alpha=0.3, linestyle='--')
    plt.tight_layout()
    
    output_file = os.path.join(output_dir, 'handover_latency.png')
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Graphique sauvegardé: {output_file}")
    plt.close()
    
    # Figure 2: Taux de livraison des paquets (PDR)
    plt.figure(figsize=(10, 6))
    plt.plot(node_counts, analysis['gmpd_pdr'], 'o-', 
             label='GMPD', linewidth=2, markersize=8, color='#2E86AB')
    plt.plot(node_counts, analysis['lorawan_pdr'], 's-', 
             label='LoRaWAN + DS', linewidth=2, markersize=8, color='#A23B72')
    
    plt.xlabel('Nombre de nœuds', fontsize=12, fontweight='bold')
    plt.ylabel('Taux de livraison des paquets (PDR) %', fontsize=12, fontweight='bold')
    plt.title('Taux de Livraison des Paquets (PDR)', fontsize=14, fontweight='bold')
    plt.legend(fontsize=11, loc='best')
    plt.grid(True, alpha=0.3, linestyle='--')
    plt.ylim([0, 100])
    plt.tight_layout()
    
    output_file = os.path.join(output_dir, 'pdr.png')
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Graphique sauvegardé: {output_file}")
    plt.close()
    
    # Figure 3: Comparaison des améliorations
    improvements_latency = []
    improvements_pdr = []
    improvements_energy = []
    
    for i, nodes in enumerate(node_counts):
        if analysis['lorawan_latency'][i] > 0:
            imp_lat = ((analysis['lorawan_latency'][i] - analysis['gmpd_latency'][i]) / 
                      analysis['lorawan_latency'][i]) * 100
            improvements_latency.append(imp_lat)
        else:
            improvements_latency.append(0)
        
        if analysis['lorawan_pdr'][i] > 0:
            imp_pdr = ((analysis['gmpd_pdr'][i] - analysis['lorawan_pdr'][i]) / 
                      analysis['lorawan_pdr'][i]) * 100
            improvements_pdr.append(imp_pdr)
        else:
            improvements_pdr.append(0)
        
        if analysis['lorawan_energy'][i] > 0:
            imp_energy = ((analysis['lorawan_energy'][i] - analysis['gmpd_energy'][i]) / 
                         analysis['lorawan_energy'][i]) * 100
            improvements_energy.append(imp_energy)
        else:
            improvements_energy.append(0)
    
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    
    # Latence
    axes[0, 0].bar(node_counts, improvements_latency, color='#06A77D', alpha=0.7)
    axes[0, 0].set_xlabel('Nombre de nœuds', fontweight='bold')
    axes[0, 0].set_ylabel('Réduction de latence (%)', fontweight='bold')
    axes[0, 0].set_title('Réduction de Latence', fontweight='bold')
    axes[0, 0].grid(True, alpha=0.3, axis='y')
    axes[0, 0].axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    
    # PDR
    axes[0, 1].bar(node_counts, improvements_pdr, color='#F18F01', alpha=0.7)
    axes[0, 1].set_xlabel('Nombre de nœuds', fontweight='bold')
    axes[0, 1].set_ylabel('Amélioration PDR (%)', fontweight='bold')
    axes[0, 1].set_title('Amélioration PDR', fontweight='bold')
    axes[0, 1].grid(True, alpha=0.3, axis='y')
    axes[0, 1].axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    
    # Énergie
    axes[1, 0].bar(node_counts, improvements_energy, color='#9C27B0', alpha=0.7)
    axes[1, 0].set_xlabel('Nombre de nœuds', fontweight='bold')
    axes[1, 0].set_ylabel('Réduction consommation (%)', fontweight='bold')
    axes[1, 0].set_title('Réduction Consommation Énergétique', fontweight='bold')
    axes[1, 0].grid(True, alpha=0.3, axis='y')
    axes[1, 0].axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    
    # Throughput
    throughput_improvements = []
    for i, nodes in enumerate(node_counts):
        if analysis['lorawan_throughput'][i] > 0:
            imp = ((analysis['gmpd_throughput'][i] - analysis['lorawan_throughput'][i]) / 
                  analysis['lorawan_throughput'][i]) * 100
            throughput_improvements.append(imp)
        else:
            throughput_improvements.append(0)
    
    axes[1, 1].bar(node_counts, throughput_improvements, color='#2196F3', alpha=0.7)
    axes[1, 1].set_xlabel('Nombre de nœuds', fontweight='bold')
    axes[1, 1].set_ylabel('Amélioration Throughput (%)', fontweight='bold')
    axes[1, 1].set_title('Amélioration Throughput', fontweight='bold')
    axes[1, 1].grid(True, alpha=0.3, axis='y')
    axes[1, 1].axhline(y=0, color='black', linestyle='-', linewidth=0.5)
    
    plt.tight_layout()
    output_file = os.path.join(output_dir, 'improvements.png')
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Graphique sauvegardé: {output_file}")
    plt.close()
    
    # Figure 4: Consommation énergétique
    plt.figure(figsize=(10, 6))
    plt.plot(node_counts, analysis['gmpd_energy'], 'o-', 
             label='GMPD', linewidth=2, markersize=8, color='#2E86AB')
    plt.plot(node_counts, analysis['lorawan_energy'], 's-', 
             label='LoRaWAN + DS', linewidth=2, markersize=8, color='#A23B72')
    plt.xlabel('Nombre de nœuds', fontsize=12, fontweight='bold')
    plt.ylabel('Consommation énergétique moyenne (mJ/nœud)', fontsize=12, fontweight='bold')
    plt.title('Consommation Énergétique par Nœud', fontsize=14, fontweight='bold')
    plt.legend(fontsize=11, loc='best')
    plt.grid(True, alpha=0.3, linestyle='--')
    plt.tight_layout()
    output_file = os.path.join(output_dir, 'energy_consumption.png')
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Graphique sauvegardé: {output_file}")
    plt.close()
    
    # Figure 5: Throughput
    plt.figure(figsize=(10, 6))
    plt.plot(node_counts, analysis['gmpd_throughput'], 'o-', 
             label='GMPD', linewidth=2, markersize=8, color='#2E86AB')
    plt.plot(node_counts, analysis['lorawan_throughput'], 's-', 
             label='LoRaWAN + DS', linewidth=2, markersize=8, color='#A23B72')
    plt.xlabel('Nombre de nœuds', fontsize=12, fontweight='bold')
    plt.ylabel('Throughput (bytes/s)', fontsize=12, fontweight='bold')
    plt.title('Throughput du Réseau', fontsize=14, fontweight='bold')
    plt.legend(fontsize=11, loc='best')
    plt.grid(True, alpha=0.3, linestyle='--')
    plt.tight_layout()
    output_file = os.path.join(output_dir, 'throughput.png')
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Graphique sauvegardé: {output_file}")
    plt.close()
    
    # Figure 6: Taux de succès des handovers
    plt.figure(figsize=(10, 6))
    plt.plot(node_counts, analysis['gmpd_ho_success'], 'o-', 
             label='GMPD', linewidth=2, markersize=8, color='#2E86AB')
    plt.plot(node_counts, analysis['lorawan_ho_success'], 's-', 
             label='LoRaWAN + DS', linewidth=2, markersize=8, color='#A23B72')
    plt.xlabel('Nombre de nœuds', fontsize=12, fontweight='bold')
    plt.ylabel('Taux de succès des handovers (%)', fontsize=12, fontweight='bold')
    plt.title('Taux de Succès des Handovers', fontsize=14, fontweight='bold')
    plt.legend(fontsize=11, loc='best')
    plt.grid(True, alpha=0.3, linestyle='--')
    plt.ylim([0, 100])
    plt.tight_layout()
    output_file = os.path.join(output_dir, 'handover_success_rate.png')
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Graphique sauvegardé: {output_file}")
    plt.close()
    
    # Figure 7: Jitter (variation de latence)
    plt.figure(figsize=(10, 6))
    plt.plot(node_counts, analysis['gmpd_jitter'], 'o-', 
             label='GMPD', linewidth=2, markersize=8, color='#2E86AB')
    plt.plot(node_counts, analysis['lorawan_jitter'], 's-', 
             label='LoRaWAN + DS', linewidth=2, markersize=8, color='#A23B72')
    plt.xlabel('Nombre de nœuds', fontsize=12, fontweight='bold')
    plt.ylabel('Jitter (ms)', fontsize=12, fontweight='bold')
    plt.title('Jitter (Variation de Latence)', fontsize=14, fontweight='bold')
    plt.legend(fontsize=11, loc='best')
    plt.grid(True, alpha=0.3, linestyle='--')
    plt.tight_layout()
    output_file = os.path.join(output_dir, 'jitter.png')
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"Graphique sauvegardé: {output_file}")
    plt.close()


def print_summary(analysis: Dict):
    """Affiche un résumé des résultats"""
    
    print("\n" + "="*70)
    print("RÉSUMÉ DES RÉSULTATS")
    print("="*70)
    
    print("\nLatence de Handover (ms):")
    print(f"{'Nodes':<10} {'GMPD':<15} {'LoRaWAN+DS':<15} {'Réduction':<15}")
    print("-" * 70)
    
    for i, nodes in enumerate(analysis['node_counts']):
        gmpd_lat = analysis['gmpd_latency'][i]
        lorawan_lat = analysis['lorawan_latency'][i]
        if lorawan_lat > 0:
            reduction = ((lorawan_lat - gmpd_lat) / lorawan_lat) * 100
            print(f"{nodes:<10} {gmpd_lat:<15.2f} {lorawan_lat:<15.2f} {reduction:<15.2f}%")
        else:
            print(f"{nodes:<10} {gmpd_lat:<15.2f} {'N/A':<15} {'N/A':<15}")
    
    print("\nTotal Handover Latency T_total HO (ms):")
    print(f"{'Nodes':<10} {'GMPD':<15} {'LoRaWAN+DS':<15} {'Reduction':<15}")
    print("-" * 70)
    
    for i, nodes in enumerate(analysis['node_counts']):
        gmpd_tot = analysis.get('gmpd_latency_total', analysis['gmpd_latency'])[i]
        lorawan_tot = analysis.get('lorawan_latency_total', analysis['lorawan_latency'])[i]
        if lorawan_tot > 0:
            reduction = ((lorawan_tot - gmpd_tot) / lorawan_tot) * 100
            print(f"{nodes:<10} {gmpd_tot:<15.2f} {lorawan_tot:<15.2f} {reduction:<15.2f}%")
        else:
            print(f"{nodes:<10} {gmpd_tot:<15.2f} {'N/A':<15} {'N/A':<15}")
    
    print("\nPacket Delivery Ratio (PDR %):")
    print(f"{'Nodes':<10} {'GMPD':<15} {'LoRaWAN+DS':<15} {'Amélioration':<15}")
    print("-" * 70)
    
    for i, nodes in enumerate(analysis['node_counts']):
        gmpd_pdr = analysis['gmpd_pdr'][i]
        lorawan_pdr = analysis['lorawan_pdr'][i]
        if lorawan_pdr > 0:
            improvement = ((gmpd_pdr - lorawan_pdr) / lorawan_pdr) * 100
            print(f"{nodes:<10} {gmpd_pdr:<15.2f} {lorawan_pdr:<15.2f} {improvement:<15.2f}%")
        else:
            print(f"{nodes:<10} {gmpd_pdr:<15.2f} {'N/A':<15} {'N/A':<15}")
    
    print("\nConsommation Énergétique (mJ/nœud):")
    print(f"{'Nodes':<10} {'GMPD':<15} {'LoRaWAN+DS':<15} {'Réduction':<15}")
    print("-" * 70)
    
    for i, nodes in enumerate(analysis['node_counts']):
        gmpd_energy = analysis['gmpd_energy'][i]
        lorawan_energy = analysis['lorawan_energy'][i]
        if lorawan_energy > 0:
            reduction = ((lorawan_energy - gmpd_energy) / lorawan_energy) * 100
            print(f"{nodes:<10} {gmpd_energy:<15.2f} {lorawan_energy:<15.2f} {reduction:<15.2f}%")
        else:
            print(f"{nodes:<10} {gmpd_energy:<15.2f} {'N/A':<15} {'N/A':<15}")
    
    print("\nThroughput (bytes/s):")
    print(f"{'Nodes':<10} {'GMPD':<15} {'LoRaWAN+DS':<15} {'Amélioration':<15}")
    print("-" * 70)
    
    for i, nodes in enumerate(analysis['node_counts']):
        gmpd_thr = analysis['gmpd_throughput'][i]
        lorawan_thr = analysis['lorawan_throughput'][i]
        if lorawan_thr > 0:
            improvement = ((gmpd_thr - lorawan_thr) / lorawan_thr) * 100
            print(f"{nodes:<10} {gmpd_thr:<15.2f} {lorawan_thr:<15.2f} {improvement:<15.2f}%")
        else:
            print(f"{nodes:<10} {gmpd_thr:<15.2f} {'N/A':<15} {'N/A':<15}")
    
    print("\nTaux de Succès des Handovers (%):")
    print(f"{'Nodes':<10} {'GMPD':<15} {'LoRaWAN+DS':<15} {'Amélioration':<15}")
    print("-" * 70)
    
    for i, nodes in enumerate(analysis['node_counts']):
        gmpd_ho = analysis['gmpd_ho_success'][i]
        lorawan_ho = analysis['lorawan_ho_success'][i]
        if lorawan_ho > 0:
            improvement = ((gmpd_ho - lorawan_ho) / lorawan_ho) * 100
            print(f"{nodes:<10} {gmpd_ho:<15.2f} {lorawan_ho:<15.2f} {improvement:<15.2f}%")
        else:
            print(f"{nodes:<10} {gmpd_ho:<15.2f} {'N/A':<15} {'N/A':<15}")
    
    print("\nJitter - Variation de Latence (ms):")
    print(f"{'Nodes':<10} {'GMPD':<15} {'LoRaWAN+DS':<15} {'Réduction':<15}")
    print("-" * 70)
    
    for i, nodes in enumerate(analysis['node_counts']):
        gmpd_jit = analysis['gmpd_jitter'][i]
        lorawan_jit = analysis['lorawan_jitter'][i]
        if lorawan_jit > 0:
            reduction = ((lorawan_jit - gmpd_jit) / lorawan_jit) * 100
            print(f"{nodes:<10} {gmpd_jit:<15.2f} {lorawan_jit:<15.2f} {reduction:<15.2f}%")
        else:
            print(f"{nodes:<10} {gmpd_jit:<15.2f} {'N/A':<15} {'N/A':<15}")


def main():
    """Fonction principale"""
    
    import sys
    
    filename = sys.argv[1] if len(sys.argv) > 1 else 'simulation_results.json'
    
    print("Analyse des résultats de simulation GMPD...")
    print(f"Fichier: {filename}")
    
    results = load_results(filename)
    
    if not results:
        print("Aucun résultat à analyser!")
        return
    
    analysis = analyze_results(results)
    print_summary(analysis)
    plot_results(analysis)
    
    print("\nAnalyse terminée!")


if __name__ == '__main__':
    main()
