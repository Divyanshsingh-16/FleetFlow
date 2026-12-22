import { AfterViewInit, Component, ElementRef, ViewChild, output } from '@angular/core';

/** Lightweight signature pad usable with mouse, pen or touch. Emits a PNG data URL. */
@Component({
  selector: 'app-signature-pad',
  template: `
    <div>
      <div class="mb-1 flex items-center justify-between">
        <span class="ff-label !mb-0">Receiver signature</span>
        <button class="text-xs font-semibold text-brand-600 hover:underline" type="button" (click)="clear()">Clear</button>
      </div>
      <canvas
        #canvas
        class="h-[160px] w-full cursor-crosshair touch-none rounded-lg border border-slate-300 bg-white"
        (pointerdown)="start($event)"
        (pointermove)="move($event)"
        (pointerup)="end($event)"
        (pointerleave)="end($event)"
      ></canvas>
      <p class="mt-1 text-[10px] text-slate-400">Draw the signature with a mouse, pen or finger.</p>
    </div>
  `,
})
export class SignaturePadComponent implements AfterViewInit {
  readonly signatureChange = output<string | null>();
  @ViewChild('canvas') canvasRef!: ElementRef<HTMLCanvasElement>;
  private ctx?: CanvasRenderingContext2D;
  private drawing = false;
  private hasContent = false;

  ngAfterViewInit(): void {
    const canvas = this.canvasRef.nativeElement;
    canvas.width = canvas.offsetWidth || 500;
    canvas.height = 160;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = '#0f2a4a';
    ctx.lineWidth = 2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    this.ctx = ctx;
  }

  private position(event: PointerEvent): { x: number; y: number } {
    const rect = this.canvasRef.nativeElement.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  start(event: PointerEvent): void {
    if (!this.ctx) return;
    this.drawing = true;
    this.hasContent = true;
    this.canvasRef.nativeElement.setPointerCapture?.(event.pointerId);
    const { x, y } = this.position(event);
    this.ctx.beginPath();
    this.ctx.moveTo(x, y);
  }

  move(event: PointerEvent): void {
    if (!this.drawing || !this.ctx) return;
    const { x, y } = this.position(event);
    this.ctx.lineTo(x, y);
    this.ctx.stroke();
  }

  end(_event: PointerEvent): void {
    if (!this.drawing) return;
    this.drawing = false;
    this.emit();
  }

  clear(): void {
    const canvas = this.canvasRef?.nativeElement;
    if (!canvas || !this.ctx) return;
    this.ctx.fillStyle = '#ffffff';
    this.ctx.fillRect(0, 0, canvas.width, canvas.height);
    this.hasContent = false;
    this.signatureChange.emit(null);
  }

  private emit(): void {
    this.signatureChange.emit(this.hasContent ? this.canvasRef.nativeElement.toDataURL('image/png') : null);
  }
}
