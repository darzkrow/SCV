import React, { useEffect, useState } from 'react';
import QRCode from 'qrcode';
import { Download, Printer } from 'lucide-react';

interface QrCodeBoxProps {
  value: string;
  title?: string;
  subtitle?: string;
  size?: number;
  showActions?: boolean;
}

export const QrCodeBox: React.FC<QrCodeBoxProps> = ({
  value,
  title,
  subtitle,
  size = 180,
  showActions = true,
}) => {
  const [dataUrl, setDataUrl] = useState<string>('');

  useEffect(() => {
    let active = true;
    if (!value) {
      setDataUrl('');
      return;
    }
    QRCode.toDataURL(value, {
      width: size,
      margin: 1,
      errorCorrectionLevel: 'M',
    })
      .then((url) => {
        if (active) setDataUrl(url);
      })
      .catch(() => {
        if (active) setDataUrl('');
      });
    return () => {
      active = false;
    };
  }, [value, size]);

  const handleDownload = () => {
    if (!dataUrl) return;
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = `${value.replace(/[^a-zA-Z0-9_-]/g, '_')}.png`;
    a.click();
  };

  const handlePrint = () => {
    if (!dataUrl) return;
    const w = window.open('', '_blank', 'width=420,height=520');
    if (!w) return;
    w.document.write(`
      <html>
        <head><title>${title || value}</title></head>
        <body style="font-family: sans-serif; text-align: center; padding: 28px;">
          ${title ? `<h2 style="margin:0 0 6px;">${title}</h2>` : ''}
          ${subtitle ? `<p style="margin:0 0 16px;color:#555;font-size:13px;">${subtitle}</p>` : ''}
          <img src="${dataUrl}" style="width:220px;height:220px;border:1px solid #ddd;padding:8px;border-radius:12px;" />
          <p style="margin-top:14px;font-family:monospace;font-size:15px;font-weight:bold;">${value}</p>
          <script>window.onload = () => { window.print(); }</script>
        </body>
      </html>
    `);
    w.document.close();
  };

  if (!dataUrl) return null;

  return (
    <div className="inline-flex flex-col items-center gap-2 p-3 rounded-2xl border bg-white border-slate-200">
      <img
        src={dataUrl}
        alt={`QR ${value}`}
        style={{ width: size, height: size }}
        className="rounded-lg"
      />
      <div className="text-center">
        {title && <div className="text-xs font-bold text-slate-800">{title}</div>}
        {subtitle && <div className="text-[11px] text-slate-500">{subtitle}</div>}
        <div className="text-[11px] font-mono font-semibold text-blue-700 mt-0.5">{value}</div>
      </div>
      {showActions && (
        <div className="flex items-center gap-2 pt-1">
          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold border border-slate-200 hover:bg-slate-50 text-slate-700"
          >
            <Download className="w-3 h-3" /> Descargar PNG
          </button>
          <button
            type="button"
            onClick={handlePrint}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-semibold border border-slate-200 hover:bg-slate-50 text-slate-700"
          >
            <Printer className="w-3 h-3" /> Imprimir
          </button>
        </div>
      )}
    </div>
  );
};
