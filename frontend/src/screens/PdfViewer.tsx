import { useEffect, useRef, useState } from "react";
import {
  getDocument,
  GlobalWorkerOptions,
  type PDFDocumentProxy,
  type RenderTask,
} from "pdfjs-dist";
import workerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";

GlobalWorkerOptions.workerSrc = workerUrl;

interface PdfViewerProps {
  source: string;
  downloadUrl: string;
  downloadName: string;
}

export default function PdfViewer({
  source,
  downloadUrl,
  downloadName,
}: PdfViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [document, setDocument] = useState<PDFDocumentProxy | null>(null);
  const [pageNumber, setPageNumber] = useState(1);
  const [zoom, setZoom] = useState(1);
  const [containerWidth, setContainerWidth] = useState(720);
  const [loadingDocument, setLoadingDocument] = useState(true);
  const [loadingPage, setLoadingPage] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoadingDocument(true);
    setError(null);
    setDocument(null);
    setPageNumber(1);

    const loadingTask = getDocument({
      url: source,
      withCredentials: true,
      rangeChunkSize: 64 * 1024,
      disableStream: true,
      disableAutoFetch: true,
    });

    void loadingTask.promise
      .then((loadedDocument) => {
        if (!active) return;
        setDocument(loadedDocument);
        setLoadingDocument(false);
      })
      .catch(() => {
        if (!active) return;
        setError("This PDF could not be displayed. Download the paper to open it.");
        setLoadingDocument(false);
      });

    return () => {
      active = false;
      void loadingTask.destroy();
    };
  }, [source]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const observer = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width;
      if (width) setContainerWidth(width);
    });
    observer.observe(container);
    setContainerWidth(container.clientWidth || window.innerWidth);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!document || !canvasRef.current || error) return;

    let active = true;
    let renderTask: RenderTask | undefined;
    const renderPage = async () => {
      setLoadingPage(true);
      const page = await document.getPage(pageNumber);
      if (!active || !canvasRef.current) return;

      const baseViewport = page.getViewport({ scale: 1 });
      const fitScale = Math.min(1.25, Math.max(0.25, (containerWidth - 24) / baseViewport.width));
      const viewport = page.getViewport({ scale: fitScale * zoom });
      const pixelRatio = window.devicePixelRatio || 1;
      const canvas = canvasRef.current;

      canvas.width = Math.floor(viewport.width * pixelRatio);
      canvas.height = Math.floor(viewport.height * pixelRatio);
      canvas.style.width = `${viewport.width}px`;
      canvas.style.height = `${viewport.height}px`;
      renderTask = page.render({
        canvas,
        viewport,
        transform:
          pixelRatio === 1
            ? undefined
            : [pixelRatio, 0, 0, pixelRatio, 0, 0],
      });
      await renderTask.promise;
      if (active) setLoadingPage(false);
    };

    void renderPage().catch((cause: unknown) => {
      if (!active) return;
      setLoadingPage(false);
      setError(
        cause instanceof Error
          ? cause.message
          : "This PDF page could not be displayed.",
      );
    });

    return () => {
      active = false;
      renderTask?.cancel();
    };
  }, [containerWidth, document, error, pageNumber, zoom]);

  return (
    <section
      aria-label="PDF viewer"
      className="overflow-hidden rounded-xl border border-line bg-[#eeede7]"
      data-testid="pdf-viewer"
    >
      <div className="flex min-h-14 flex-wrap items-center justify-between gap-2 border-b border-line bg-white px-3 py-2 sm:px-4">
        <div className="flex items-center gap-1">
          <button
            aria-label="Zoom out"
            className="min-h-11 min-w-11 rounded-full text-sm font-semibold hover:bg-stone-100 disabled:opacity-40"
            disabled={zoom <= 0.75}
            onClick={() => setZoom((value) => Math.max(0.75, value - 0.25))}
            type="button"
          >
            −
          </button>
          <span className="min-w-12 text-center text-xs tabular-nums text-slate-600">
            {Math.round(zoom * 100)}%
          </span>
          <button
            aria-label="Zoom in"
            className="min-h-11 min-w-11 rounded-full text-sm font-semibold hover:bg-stone-100 disabled:opacity-40"
            disabled={zoom >= 2}
            onClick={() => setZoom((value) => Math.min(2, value + 0.25))}
            type="button"
          >
            +
          </button>
        </div>

        {document && (
          <div className="flex items-center gap-1 text-xs text-slate-600">
            <button
              aria-label="Previous PDF page"
              className="min-h-11 min-w-11 rounded-full hover:bg-stone-100 disabled:opacity-40"
              disabled={pageNumber <= 1}
              onClick={() => setPageNumber((value) => Math.max(1, value - 1))}
              type="button"
            >
              ‹
            </button>
            <span aria-live="polite" className="tabular-nums">
              Page {pageNumber} of {document.numPages}
            </span>
            <button
              aria-label="Next PDF page"
              className="min-h-11 min-w-11 rounded-full hover:bg-stone-100 disabled:opacity-40"
              disabled={pageNumber >= document.numPages}
              onClick={() =>
                setPageNumber((value) => Math.min(document.numPages, value + 1))
              }
              type="button"
            >
              ›
            </button>
          </div>
        )}
      </div>

      <div
        className="relative flex min-h-80 justify-center overflow-auto p-3 sm:min-h-[36rem] sm:p-6"
        ref={containerRef}
      >
        {(loadingDocument || loadingPage) && !error && (
          <div
            aria-label="Loading PDF page"
            className="absolute inset-0 z-10 grid place-items-center bg-[#eeede7]/80"
            role="status"
          >
            <span className="text-sm font-medium text-slate-700">
              Loading page…
            </span>
          </div>
        )}
        {error ? (
          <div className="m-auto max-w-sm text-center">
            <p className="text-sm font-medium text-ink">{error}</p>
            <a
              className="mt-4 inline-flex min-h-11 items-center rounded-xl bg-[#171717] px-4 text-sm font-semibold text-white"
              download={downloadName}
              href={downloadUrl}
            >
              Download the paper
            </a>
          </div>
        ) : (
          <canvas
            aria-label={
              document
                ? `PDF page ${pageNumber} of ${document.numPages}`
                : "PDF page preview"
            }
            className="my-auto h-auto max-w-full bg-white shadow-[0_3px_15px_rgba(30,30,20,0.12)]"
            ref={canvasRef}
            role="img"
          />
        )}
      </div>
    </section>
  );
}
