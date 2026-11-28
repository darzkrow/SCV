/**
 * WebcamCapture - Componente de captura fotográfica adaptativa
 * Soporta: Webcam USB (Desktop), Cámara frontal/trasera (Tablet), Fallback a input file
 */

import React, { useRef, useState, useEffect, useCallback } from 'react';
import { Camera, RotateCcw, X, Check, Loader2, AlertTriangle } from 'lucide-react';
import { useCamera, usePhotoCapture } from '../../hooks/useCamera';

interface WebcamCaptureProps {
  onCapture: (blob: Blob) => void;
  onCancel?: () => void;
  title?: string;
  description?: string;
  facingMode?: 'user' | 'environment';
  maxSizeMB?: number;
}

const WebcamCapture: React.FC<WebcamCaptureProps> = ({
  onCapture,
  onCancel,
  title = 'Captura Fotográfica',
  description = 'Toma una foto del visitante usando la cámara del dispositivo',
  facingMode = 'environment',
  maxSizeMB = 3,
}) => {
  const [step, setStep] = useState<'camera' | 'preview' | 'permission'>('permission');
  const [permissionGranted, setPermissionGranted] = useState(false);
  const [photoBlob, setPhotoBlob] = useState<Blob | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement>(null);

  const cameraOptions = React.useMemo(() => ({
    facingMode: facingMode as 'user' | 'environment',
    width: { ideal: 1280, min: 640 },
    height: { ideal: 720, min: 480 },
    aspectRatio: 4 / 3,
    autoStart: false,
  }), [facingMode]);

  const {
    stream,
    isActive,
    hasMultipleCameras,
    start,
    stop,
    switchCamera,
  } = useCamera(cameraOptions);

  const { capture, clear: clearPhoto, isCapturing, error: captureError } = usePhotoCapture();

  // Conectar MediaStream al elemento video HTML5
  useEffect(() => {
    if (videoRef.current && stream) {
      videoRef.current.srcObject = stream;
    }
  }, [stream]);

  const handleStartCamera = useCallback(async () => {
    setIsLoading(true);
    try {
      await start();
      setPermissionGranted(true);
      setStep('camera');
    } catch {
      setError('No se pudo acceder a la cámara. Verifica los permisos.');
    } finally {
      setIsLoading(false);
    }
  }, [start]);

  const handleCapture = useCallback(async () => {
    if (!videoRef.current) return;

    setIsLoading(true);
    try {
      const blob = await capture(videoRef.current);
      if (blob) {
        const sizeMB = blob.size / (1024 * 1024);
        if (sizeMB > maxSizeMB) {
          setError(`La foto excede el tamaño máximo de ${maxSizeMB}MB`);
          return;
        }

        setPhotoBlob(blob);
        setStep('preview');
      }
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : 'Error al capturar la foto';
      setError(errorMsg);
    } finally {
      setIsLoading(false);
    }
  }, [capture, maxSizeMB]);

  const handleRetake = useCallback(() => {
    clearPhoto();
    setStep('camera');
  }, [clearPhoto]);

  const handleConfirm = useCallback(() => {
    if (photoBlob) {
      onCapture(photoBlob);
    }
  }, [onCapture, photoBlob]);

  const handleCancel = useCallback(() => {
    stop();
    onCancel?.();
  }, [stop, onCancel]);

  // Verificar permisos al montar
  useEffect(() => {
    let isMounted = true;
    const checkPermission = async () => {
      try {
        if (!navigator.permissions?.query) {
          if (isMounted) setPermissionGranted(true);
          return;
        }
        const permission = await navigator.permissions.query({ name: 'camera' as PermissionName });
        if (isMounted) {
          setPermissionGranted(permission.state === 'granted');
        }
        permission.onchange = () => {
          if (isMounted && permission.state === 'granted') {
            setPermissionGranted(true);
          }
        };
      } catch {
        if (isMounted) setPermissionGranted(true);
      }
    };

    checkPermission();
    return () => {
      isMounted = false;
    };
  }, []);

  // Iniciar cámara si hay permiso concedido
  useEffect(() => {
    if (permissionGranted) {
      setStep('camera');
      start().catch(() => {
        setError('No se pudo inicializar la cámara. Verifica los permisos de hardware.');
      });
    }

    return () => {
      stop();
    };
  }, [permissionGranted]);

  if (step === 'permission') {
    return (
      <div className="flex flex-col items-center justify-center p-8 bg-white rounded-2xl border border-slate-200 shadow-sm max-w-md mx-auto">
        <Camera className="w-16 h-16 text-primary mb-4" />
        <h3 className="text-xl font-bold text-slate-800 mb-2">Permiso de Cámara Requerido</h3>
        <p className="text-slate-600 text-center mb-6">
          SCGV necesita acceso a la cámara para capturar fotos de visitantes.
          Haz clic en "Permitir" cuando el navegador lo solicite.
        </p>
        <button
          onClick={handleStartCamera}
          disabled={isLoading}
          className="w-full btn-primary py-3 rounded-xl font-medium"
        >
          {isLoading ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin mr-2" />
              Verificando...
            </>
          ) : (
            'Permitir Acceso a Cámara'
          )}
        </button>
        {error && (
          <div className="mt-4 text-red-600 text-sm" role="alert">
            {error}
          </div>
        )}
      </div>
    );
  }

  if (step === 'camera') {
    return (
      <div className="flex flex-col h-full bg-white rounded-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-slate-200">
          <div>
            <h3 className="text-lg font-bold text-slate-800">{title}</h3>
            <p className="text-sm text-slate-500">{description}</p>
          </div>
          <div className="flex items-center gap-2">
            {hasMultipleCameras && (
              <button
                onClick={switchCamera}
                className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 transition-colors"
                aria-label="Cambiar cámara"
                title="Cambiar cámara"
              >
                <RotateCcw className="w-5 h-5" />
              </button>
            )}
            <button
              onClick={handleCancel}
              className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 transition-colors"
              aria-label="Cancelar"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Video Preview */}
        <div className="relative flex-1 bg-slate-900 flex items-center justify-center overflow-hidden">
          {stream && isActive ? (
            <video
              ref={videoRef}
              autoPlay
              playsInline
              muted
              className="w-full h-full object-cover"
              style={{ transform: facingMode === 'user' ? 'scaleX(-1)' : 'none' }}
            />
          ) : (
            <div className="text-center text-slate-400">
              <Loader2 className="w-12 h-12 animate-spin mx-auto mb-4" />
              <p>Iniciando cámara...</p>
            </div>
          )}
          {error && (
            <div className="absolute bottom-4 left-4 right-4">
              <div className="bg-red-600/90 text-white px-4 py-2 rounded-lg text-sm flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                <span>{error}</span>
              </div>
            </div>
          )}
          {captureError && (
            <div className="absolute top-4 left-4 right-4">
              <div className="bg-amber-600/90 text-white px-4 py-2 rounded-lg text-sm flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                <span>{captureError}</span>
              </div>
            </div>
          )}
        </div>

        {/* Controls */}
        <div className="flex items-center justify-center gap-6 p-6 bg-slate-50 border-t border-slate-200">
          <button
            onClick={handleCancel}
            className="flex-1 btn-secondary py-3 rounded-xl font-medium"
            disabled={isLoading}
          >
            Cancelar
          </button>
          <button
            onClick={handleCapture}
            className="flex-1 btn-primary py-3 rounded-xl font-medium"
            disabled={isLoading || isCapturing}
          >
            {isLoading || isCapturing ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin mr-2" />
                Capturando...
              </>
            ) : (
              'Capturar Foto'
            )}
          </button>
        </div>
      </div>
    );
  }

  if (step === 'preview') {
    return (
      <div className="flex flex-col h-full bg-white rounded-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-slate-200">
          <h3 className="text-lg font-bold text-slate-800">Vista Previa</h3>
          <div className="flex gap-2">
            <button
              onClick={handleRetake}
              className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 transition-colors"
              aria-label="Retomar foto"
            >
              <RotateCcw className="w-5 h-5" />
            </button>
            <button
              onClick={handleCancel}
              className="p-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-600 transition-colors"
              aria-label="Cancelar"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Preview Image */}
        <div className="flex-1 flex items-center justify-center bg-slate-100 p-4">
          {photoBlob && (
            <img
              src={URL.createObjectURL(photoBlob)}
              alt="Vista previa de la foto capturada"
              className="max-w-full max-h-[60vh] rounded-xl shadow-lg"
            />
          )}
        </div>

        {/* Actions */}
        <div className="flex items-center justify-center gap-4 p-6 bg-slate-50 border-t border-slate-200">
          <button
            onClick={handleRetake}
            className="flex-1 btn-secondary py-3 rounded-xl font-medium"
          >
            <RotateCcw className="w-5 h-5 mr-2" />
            Retomar
          </button>
          <button
            onClick={handleConfirm}
            className="flex-1 btn-primary py-3 rounded-xl font-medium"
          >
            <Check className="w-5 h-5 mr-2" />
            Confirmar
          </button>
        </div>
      </div>
    );
  }

  return null;
};

// Helper component para selector de cámara
export const CameraSelector: React.FC<{
  devices: MediaDeviceInfo[];
  currentDeviceId: string;
  onChange: (deviceId: string) => void;
}> = ({ devices, currentDeviceId, onChange }) => {
  if (devices.length <= 1) return null;

  return (
    <select
      value={currentDeviceId}
      onChange={(e) => onChange(e.target.value)}
      className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent"
    >
      {devices.map((device) => (
        <option key={device.deviceId} value={device.deviceId}>
          {device.label || `Cámara ${device.deviceId.slice(0, 8)}...`}
        </option>
      ))}
    </select>
  );
};

export default WebcamCapture;