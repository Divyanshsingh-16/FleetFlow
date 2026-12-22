import { AfterViewInit, Component, ElementRef, OnDestroy, ViewChild, effect, input } from '@angular/core';
import { Chart, ChartDataset, ChartType } from 'chart.js/auto';

@Component({
  selector: 'app-chart',
  template: `
    <div class="relative w-full" [style.height]="height()">
      <canvas #canvas></canvas>
    </div>
  `,
})
export class ChartComponent implements AfterViewInit, OnDestroy {
  type = input<ChartType>('bar');
  labels = input<string[]>([]);
  datasets = input<ChartDataset[]>([]);
  height = input('260px');
  showLegend = input(true);

  @ViewChild('canvas') canvas!: ElementRef<HTMLCanvasElement>;
  private chart?: Chart;

  constructor() {
    effect(() => {
      const type = this.type();
      const labels = this.labels();
      const datasets = this.datasets();
      if (!this.chart) return;
      this.chart.data.labels = labels;
      this.chart.data.datasets = datasets as never;
      (this.chart.config as unknown as { type: ChartType }).type = type;
      this.chart.update();
    });
  }

  ngAfterViewInit(): void {
    this.chart = new Chart(this.canvas.nativeElement, {
      type: this.type(),
      data: { labels: this.labels(), datasets: this.datasets() as never },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'index', intersect: false },
        plugins: {
          legend: { display: this.showLegend(), position: 'bottom', labels: { usePointStyle: true, boxWidth: 8, font: { size: 11 } } },
        },
        scales: {
          x: { grid: { display: false }, ticks: { font: { size: 11 } } },
          y: { beginAtZero: true, grid: { color: '#eef2f7' }, ticks: { font: { size: 11 } } },
        },
      },
    });
  }

  ngOnDestroy(): void {
    this.chart?.destroy();
  }
}
