import { useCallback, useEffect, useRef, useState } from "react";
import { apiV2 } from "../api_v2";
import type { JobProgressEvent, JobStage } from "../types_v2";

export const STAGE_LABELS: Record<JobStage, string> = {
  queued: "Queued",
  planning: "Planning Outline & Structure",
  pdf_render: "Rendering PDF Pages (PyMuPDF)",
  vision_extract: "Extracting Copy & Visual Assets",
  image_gen: "Generating Slides (Nano Banana)",
  photo_restore: "Restoring Crisp Original Photos",
  inpainting: "Hard-Mask Local Inpainting",
  upscale_4k: "4K Super-Resolution Upscaling",
  layer_reconstruct: "Reconstructing Editable Layers",
  pptx_build: "Building Native PPTX & Notes",
  qa_audit: "Running Visual QA Audit",
  completed: "Completed",
  failed: "Failed",
};

interface UseJobStreamOptions {
  projectId: string | null;
  onFinished?: (evt: JobProgressEvent) => void;
  onProgress?: (evt: JobProgressEvent) => void;
}

export function useJobStream({ projectId, onFinished, onProgress }: UseJobStreamOptions) {
  const [activeJob, setActiveJob] = useState<JobProgressEvent | null>(null);
  const [connected, setConnected] = useState(false);
  const esRef = useRef<EventSource | null>(null);
  const errorCountRef = useRef(0);

  const onFinishedRef = useRef(onFinished);
  const onProgressRef = useRef(onProgress);
  onFinishedRef.current = onFinished;
  onProgressRef.current = onProgress;

  const disconnect = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
    errorCountRef.current = 0;
    setConnected(false);
  }, []);

  const subscribe = useCallback(
    (jobId: string) => {
      disconnect();
      const es = new EventSource(`/api/jobs/${jobId}/events`);
      esRef.current = es;
      setConnected(true);

      es.addEventListener("progress", (raw: MessageEvent) => {
        errorCountRef.current = 0;
        try {
          const evt = JSON.parse(raw.data) as JobProgressEvent;
          setActiveJob(evt);
          onProgressRef.current?.(evt);
          if (evt.status === "completed" || evt.status === "failed" || evt.status === "partial") {
            disconnect();
            onFinishedRef.current?.(evt);
          }
        } catch {
          // ignore malformed heartbeat
        }
      });

      es.addEventListener("error", (raw: Event) => {
        if (raw instanceof MessageEvent && typeof raw.data === "string" && raw.data.length > 0) {
          disconnect();
        }
      });

      es.onerror = () => {
        errorCountRef.current += 1;
        setConnected(false);
        if (errorCountRef.current >= 3) {
          disconnect();
        }
      };
    },
    [disconnect]
  );

  // Auto-recover running jobs after browser refresh
  useEffect(() => {
    if (!projectId) {
      disconnect();
      setActiveJob(null);
      return;
    }
    let cancelled = false;
    apiV2
      .getActiveJobs(projectId)
      .then(({ jobs }) => {
        if (!cancelled && jobs.length > 0) {
          setActiveJob(jobs[0]);
          subscribe(jobs[0].job_id);
        }
      })
      .catch(() => {});

    return () => {
      cancelled = true;
      disconnect();
    };
  }, [projectId, disconnect, subscribe]);

  return {
    activeJob,
    connected,
    stageLabel: activeJob ? STAGE_LABELS[activeJob.stage] || activeJob.stage : "",
    subscribe,
    clearJob: () => {
      disconnect();
      setActiveJob(null);
    },
  };
}
