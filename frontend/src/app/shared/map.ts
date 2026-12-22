import { AfterViewInit, Component, ElementRef, OnDestroy, ViewChild, effect, inject, input } from '@angular/core';
import { MAP_PROVIDER, MapHandle, MapMarker, MapPoint } from '../core/map-provider';

@Component({
  selector: 'app-map',
  template: `
    <div class="relative w-full" [style.height]="height()">
      <div #host class="h-full w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100"></div>
      @if (!configured) {
        <div class="absolute inset-0 flex flex-col items-center justify-center gap-1 rounded-xl bg-slate-50/90 p-6 text-center">
          <span class="material-symbols-outlined !text-[36px] text-slate-300">map</span>
          <p class="text-sm font-semibold text-slate-700">Map provider not configured</p>
          <p class="max-w-md text-xs text-slate-500">
            The selected map provider needs an API key and SDK adapter. Set MAP_PROVIDER=leaflet for OpenStreetMap
            (no key required) or configure your provider in the environment.
          </p>
        </div>
      }
    </div>
  `,
})
export class MapComponent implements AfterViewInit, OnDestroy {
  markers = input<MapMarker[]>([]);
  route = input<MapPoint[]>([]);
  center = input<MapPoint | undefined>(undefined);
  zoom = input(6);
  fitMarkers = input(true);
  height = input('320px');

  @ViewChild('host') host!: ElementRef<HTMLElement>;
  private readonly provider = inject(MAP_PROVIDER);
  private handle?: MapHandle;
  readonly configured = this.provider.isConfigured();

  constructor() {
    effect(() => {
      const markers = this.markers();
      if (this.handle) this.handle.setMarkers(markers);
    });
    effect(() => {
      const route = this.route();
      if (this.handle) this.handle.setRoute(route);
    });
  }

  ngAfterViewInit(): void {
    if (!this.configured) return;
    try {
      this.handle = this.provider.create(this.host.nativeElement, {
        center: this.center(),
        zoom: this.zoom(),
        fitMarkers: this.fitMarkers(),
      });
      this.handle.setMarkers(this.markers());
      this.handle.setRoute(this.route());
    } catch {
      // Provider failed to initialize; the overlay message stays visible via configuration checks.
    }
  }

  ngOnDestroy(): void {
    this.handle?.destroy();
  }
}
