"""
Generate architecture diagram for NFL Pass Analytics Pipeline.
Creates a professional diagram showing the Medallion Architecture data flow.
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

def create_diagram():
    fig, ax = plt.subplots(1, 1, figsize=(16, 9))
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis('off')
    fig.patch.set_facecolor('#1a1a2e')
    ax.set_facecolor('#1a1a2e')

    # Color palette
    colors = {
        'source': '#e94560',
        'bronze': '#cd7f32',
        'silver': '#c0c0c0',
        'gold': '#ffd700',
        'snowflake': '#29b5e8',
        'powerbi': '#f2c811',
        'box_bg': '#16213e',
        'text': '#ffffff',
        'subtitle': '#a0a0b0',
        'arrow': '#4a90d9',
    }

    # ── Title ──
    ax.text(8, 8.4, 'NFL Pass Analytics Pipeline', fontsize=22, fontweight='bold',
            color=colors['text'], ha='center', va='center')
    ax.text(8, 7.9, 'End-to-End Data Engineering with Medallion Architecture',
            fontsize=12, color=colors['subtitle'], ha='center', va='center')

    # ── Helper: draw a rounded box with icon text ──
    def draw_box(x, y, w, h, label, sublabel, color, icon=None):
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.1",
                             facecolor=colors['box_bg'], edgecolor=color, linewidth=2)
        ax.add_patch(box)
        # Color bar at top
        bar = FancyBboxPatch((x, y + h - 0.35), w, 0.35, boxstyle="round,pad=0.05",
                             facecolor=color, edgecolor='none', alpha=0.9)
        ax.add_patch(bar)
        ax.text(x + w/2, y + h - 0.17, label, fontsize=10, fontweight='bold',
                color='#000000' if color in ['#ffd700', '#f2c811', '#c0c0c0'] else '#ffffff',
                ha='center', va='center')
        ax.text(x + w/2, y + h/2 - 0.15, sublabel, fontsize=8,
                color=colors['subtitle'], ha='center', va='center', wrap=True)

    def draw_arrow(x1, y1, x2, y2):
        ax.annotate('', xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle='->', color=colors['arrow'],
                                    lw=2.5, connectionstyle='arc3,rad=0'))

    # ── Data Source ──
    draw_box(0.3, 3.5, 2.2, 2.5, 'Data Source', 'NFL Big Data Bowl\n(Kaggle)\n\n36 Tracking CSVs\n+ Supplementary Data',
             colors['source'])

    # ── Databricks section ──
    # Outer container
    db_box = FancyBboxPatch((3.3, 2.5), 7.4, 4.5, boxstyle="round,pad=0.15",
                            facecolor='#0f1629', edgecolor='#ff3621', linewidth=2,
                            linestyle='--')
    ax.add_patch(db_box)
    ax.text(7, 6.65, 'Databricks Community Edition', fontsize=12, fontweight='bold',
            color='#ff3621', ha='center', va='center')
    ax.text(7, 6.3, 'Medallion Architecture (Delta Lake)', fontsize=9,
            color=colors['subtitle'], ha='center', va='center')

    # Bronze
    draw_box(3.6, 3.3, 2.1, 2.5, 'Bronze', 'Raw Ingestion\n\ntracking_input\ntracking_output\nsupplementary_data',
             colors['bronze'])

    # Silver
    draw_box(6, 3.3, 2.1, 2.5, 'Silver', 'Feature Engineering\n\nseparation_by_frame\nreaction_metrics\n(PySpark)',
             colors['silver'])

    # Gold
    draw_box(8.4, 3.3, 2.1, 2.5, 'Gold', 'Aggregated Tables\n\ngames, plays\nseparation_metrics\nplay_analysis',
             colors['gold'])

    # ── Snowflake ──
    draw_box(11.3, 3.5, 2.2, 2.5, 'Snowflake', 'Data Warehouse\n\n4 Tables + 1 View\nVW_PLAY_ANALYSIS\n(Analytics-Ready)',
             colors['snowflake'])

    # ── Power BI ──
    draw_box(14, 3.5, 1.7, 2.5, 'Power BI', 'Dashboard\n\n6 Pages\nInteractive\nAnalytics',
             colors['powerbi'])

    # ── Arrows ──
    draw_arrow(2.5, 4.75, 3.6, 4.75)   # Source → Bronze
    draw_arrow(5.7, 4.55, 6.0, 4.55)    # Bronze → Silver
    draw_arrow(8.1, 4.55, 8.4, 4.55)    # Silver → Gold
    draw_arrow(10.5, 4.75, 11.3, 4.75)  # Gold → Snowflake
    draw_arrow(13.5, 4.75, 14.0, 4.75)  # Snowflake → Power BI

    # ── Tech stack bar at bottom ──
    techs = ['Python', 'PySpark', 'Delta Lake', 'Databricks', 'Snowflake', 'PostgreSQL', 'Power BI']
    tech_colors = ['#3776ab', '#e25a1c', '#00add8', '#ff3621', '#29b5e8', '#336791', '#f2c811']
    start_x = 2.0
    for i, (tech, tc) in enumerate(zip(techs, tech_colors)):
        x = start_x + i * 1.8
        badge = FancyBboxPatch((x, 0.5), 1.5, 0.6, boxstyle="round,pad=0.05",
                               facecolor=tc, edgecolor='none', alpha=0.85)
        ax.add_patch(badge)
        ax.text(x + 0.75, 0.8, tech, fontsize=8, fontweight='bold',
                color='#000000' if tc in ['#f2c811', '#c0c0c0', '#00add8'] else '#ffffff',
                ha='center', va='center')

    ax.text(8, 1.5, 'Tech Stack', fontsize=10, fontweight='bold',
            color=colors['subtitle'], ha='center', va='center')

    # ── Local alternative path (subtle) ──
    ax.text(7, 2.7, 'Alternative local path: Python/pandas → PostgreSQL → Power BI',
            fontsize=8, color='#606080', ha='center', va='center', style='italic')

    plt.tight_layout()
    output_path = '../../docs/architecture_diagram.png'
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"Architecture diagram saved to {output_path}")


if __name__ == '__main__':
    create_diagram()
