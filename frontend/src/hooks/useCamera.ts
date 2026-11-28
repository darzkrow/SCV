/**
 * Hook para captura de cámara adaptativa (Webcam + Tablet Frontal/Trasera)
 * Parte de la arquitectura PWA Offline-First del SCGV
 */

import { useState, useEffect, useRef, useCallback } from 'react';

export type CameraFacingMode = 'user' | 'environment';

export interface CameraState {
  stream: MediaStream | null;
  isActive: boolean;
  error: string | null;
  facingMode: CameraFacingMode;
  hasMultipleCameras: boolean;
  devices: MediaDeviceInfo[];
}

export interface UseCameraOptions {
  facingMode?: CameraFacingMode;
  width?: { ideal: number; min: number };
  height?: { ideal: number; min: number };
  aspectRatio?: number;
  autoStart?: boolean;
}

export function useCamera(options: UseCameraOptions = {}): CameraState & {
  start: () => Promise<void>;
  stop: () => void;
  switchCamera: () => Promise<void>;
  capturePhoto: () => Promise<Blob | null>;
  retake: () => void;
} {
  const optionsRef = useRef(options);
  optionsRef.current = options;

  const initialFacingMode = options.facingMode || 'environment';
  const autoStart = options.autoStart ?? false;

  const [state, setState] = useState<CameraState>({
    stream: null,
    isActive: false,
    error: null,
    facingMode: initialFacingMode,
    hasMultipleCameras: false,
    devices: [],
  });

  const streamRef = useRef<MediaStream | null>(null);
  const isActiveRef = useRef<boolean>(false);
  const facingModeRef = useRef<CameraFacingMode>(initialFacingMode);
  const videoRef = useRef<HTMLVideoElement>(null);
  const photoBlobRef = useRef<Blob | null>(null);

  // Enumerar dispositivos disponibles
  const enumerateDevices = useCallback(async () => {
    try {
      if (!navigator.mediaDevices?.enumerateDevices) return;
      const devices = await navigator.mediaDevices.enumerateDevices();
      const videoDevices = devices.filter((d) => d.kind === 'videoinput');
      setState((prev) => ({
        ...prev,
        devices: videoDevices,
        hasMultipleCameras: videoDevices.length > 1,
      }));
    } catch (error) {
      console.warn('[useCamera] Error enumerando dispositivos:', error);
    }
  }, []);

  // Iniciar cámara
  const start = useCallback(async () => {
    if (isActiveRef.current) return;

    try {
      setState((prev) => ({ ...prev, error: null }));
      const opts = optionsRef.current;
      const currentFacing = facingModeRef.current;

      const constraints: MediaStreamConstraints = {
        video: {
          width: opts.width || { ideal: 1280, min: 640 },
          height: opts.height || { ideal: 720, min: 480 },
          aspectRatio: opts.aspectRatio || 4 / 3,
          facingMode: currentFacing,
        },
        audio: false,
      };

      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      streamRef.current = stream;
      isActiveRef.current = true;

      setState((prev) => ({
        ...prev,
        stream,
        isActive: true,
        error: null,
      }));

      // Enumerar dispositivos después de obtener permiso
      enumerateDevices();
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : 'Error al acceder a la cámara';
      isActiveRef.current = false;
      setState((prev) => ({ ...prev, error: errorMsg, isActive: false }));
      console.warn('[useCamera] Error iniciando cámara:', error);
    }
  }, [enumerateDevices]);

  // Detener cámara
  const stop = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    isActiveRef.current = false;
    setState((prev) => ({ ...prev, stream: null, isActive: false }));
  }, []);

  // Cambiar cámara (frontal/trasera)
  const switchCamera = useCallback(async () => {
    const newFacingMode: CameraFacingMode = facingModeRef.current === 'user' ? 'environment' : 'user';
    facingModeRef.current = newFacingMode;
    setState((prev) => ({ ...prev, facingMode: newFacingMode }));

    if (isActiveRef.current) {
      stop();
      await new Promise((resolve) => setTimeout(resolve, 300));
      await start();
    }
  }, [start, stop]);

  // Capturar foto
  const capturePhoto = useCallback(async (): Promise<Blob | null> => {
    if (!streamRef.current || !videoRef.current) {
      return null;
    }

    const video = videoRef.current;
    const canvas = document.createElement('canvas');

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    const ctx = canvas.getContext('2d');
    if (!ctx) return null;

    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    return new Promise((resolve) => {
      canvas.toBlob(
        (blob) => {
          if (blob) {
            photoBlobRef.current = blob;
            resolve(blob);
          } else {
            resolve(null);
          }
        },
        'image/webp',
        0.85
      );
    });
  }, []);

  // Reintentar foto
  const retake = useCallback(() => {
    photoBlobRef.current = null;
  }, []);

  // Cleanup al desmontar
  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        isActiveRef.current = false;
      }
    };
  }, []);

  // Auto-start si está habilitado
  useEffect(() => {
    if (autoStart && !isActiveRef.current) {
      start().catch(console.error);
    }
  }, [autoStart, start]);

  return {
    ...state,
    start,
    stop,
    switchCamera,
    capturePhoto,
    retake,
  };
}

/**
 * Hook simplificado para captura de foto única (para check-in)
 */
export function usePhotoCapture() {
  const [photoBlob, setPhotoBlob] = useState<Blob | null>(null);
  const [isCapturing, setIsCapturing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const capture = useCallback(async (videoElement: HTMLVideoElement): Promise<Blob | null> => {
    if (!videoElement) return null;

    setIsCapturing(true);
    setError(null);

    try {
      const canvas = document.createElement('canvas');
      canvas.width = videoElement.videoWidth;
      canvas.height = videoElement.videoHeight;

      const ctx = canvas.getContext('2d');
      if (!ctx) throw new Error('No se pudo obtener contexto 2D');

      ctx.drawImage(videoElement, 0, 0, canvas.width, canvas.height);

      const blob = await new Promise<Blob | null>((resolve) => {
        canvas.toBlob((blob) => resolve(blob), 'image/webp', 0.85);
      });

      if (blob) {
        setPhotoBlob(blob);
        return blob;
      }

      throw new Error('No se pudo generar el blob de la imagen');
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : 'Error capturando foto';
      setError(errorMsg);
      return null;
    } finally {
      setIsCapturing(false);
    }
  }, []);

  const clear = useCallback(() => {
    setPhotoBlob(null);
    setError(null);
  }, []);

  return {
    photoBlob,
    isCapturing,
    error,
    capture,
    clear,
  };
}

