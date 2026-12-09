// ui/features/files/components/MediaPicker.tsx

'use client';

import { useState, useEffect, useRef } from 'react';
import { getFiles, setFilePublic, uploadFiles, type FileResource } from '@/shared/api';
import { resolveUploadUrl } from '@/shared/lib/config';

type MediaType = 'image' | 'video';

interface PublicMedia {
  id: string;
  url: string;
  filename: string;
  media_type: MediaType;
}

interface MediaPickerProps {
  value: string;
  onChange: (path: string, mediaType: MediaType) => void;
  label?: string;
  mediaTypeFilter?: MediaType | 'all';
}

const PICKER_LIMIT = 100;

function toMedia(file: FileResource): PublicMedia | null {
  const mime = file.mime_type || '';
  if (!file.public_url || !/^(image|video)\//.test(mime)) return null;
  return {
    id: file.id,
    url: file.public_url,
    filename: file.display_name || file.filename || file.id,
    media_type: mime.startsWith('video/') ? 'video' : 'image',
  };
}

function VideoThumb({ src }: { src: string }) {
  return (
    <div className="w-full h-full flex items-center justify-center bg-gray-900"> {/* css-check-ignore */}
      <video src={src} className="max-w-full max-h-full object-contain" muted />
      <div className="absolute inset-0 flex items-center justify-center">
        <div className="bg-black/50 rounded-full p-1">
          <svg className="w-4 h-4 text-white" fill="currentColor" viewBox="0 0 20 20">
            <path d="M6.3 2.841A1.5 1.5 0 004 4.11V15.89a1.5 1.5 0 002.3 1.269l9.344-5.89a1.5 1.5 0 000-2.538L6.3 2.84z" />
          </svg>
        </div>
      </div>
    </div>
  );
}

/** Pick a public image or video from the super org's Files, or upload one; uploads are made public. */
export default function MediaPicker({
  value,
  onChange,
  label = 'Select Media',
  mediaTypeFilter = 'all',
}: MediaPickerProps) {
  const [files, setFiles] = useState<PublicMedia[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<MediaType | 'all'>(mediaTypeFilter);
  const uploadInput = useRef<HTMLInputElement>(null);

  // Sync filter during render when mediaTypeFilter prop changes (Pattern B).
  const [prevMediaTypeFilter, setPrevMediaTypeFilter] = useState(mediaTypeFilter);
  if (mediaTypeFilter !== prevMediaTypeFilter) {
    setPrevMediaTypeFilter(mediaTypeFilter);
    setFilter(mediaTypeFilter);
  }

  useEffect(() => {
    const fetchFiles = async () => {
      if (!isOpen) return;

      setIsLoading(true);
      setError(null);
      try {
        const page = await getFiles(1, PICKER_LIMIT, { isPublic: true });
        setFiles(page.items.map(toMedia).filter((m): m is PublicMedia => m !== null));
      } catch (err) {
        console.error('Failed to fetch public media:', err);
        setError('Failed to load media files');
      } finally {
        setIsLoading(false);
      }
    };

    fetchFiles();
  }, [isOpen]);

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    setIsUploading(true);
    setError(null);
    try {
      const [uploaded] = await uploadFiles(file);
      const media = toMedia(await setFilePublic(uploaded.id, true));
      if (!media) {
        throw new Error('Only images and videos can be used here');
      }
      setFiles((prev) => [media, ...prev]);
      onChange(media.url, media.media_type);
      setIsOpen(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setIsUploading(false);
    }
  };

  const filteredFiles = files.filter(
    (file) => filter === 'all' || file.media_type === filter
  );

  const selectedFile = files.find((f) => f.url === value);
  const isVideo = selectedFile?.media_type === 'video' || /\.(mp4|webm|mov)$/i.test(value || '');
  const accept = mediaTypeFilter === 'video' ? 'video/*' : mediaTypeFilter === 'image' ? 'image/*' : 'image/*,video/*';

  return (
    <div className="space-y-2">
      <label className="form-label">
        {label}
      </label>

      {/* Current Selection Preview */}
      <div className="flex items-center gap-4">
        {value ? (
          <div className="relative w-24 h-24 rounded-lg overflow-hidden border border-primary bg-card">
            {isVideo ? (
              <VideoThumb src={resolveUploadUrl(value) ?? value} />
            ) : (
              // eslint-disable-next-line @next/next/no-img-element -- served from the API origin
              <img src={resolveUploadUrl(value)} alt="Selected media" className="w-full h-full object-cover" />
            )}
          </div>
        ) : (
          <div className="w-24 h-24 rounded-lg border-2 border-dashed border-primary flex items-center justify-center">
            <span className="text-muted text-xs text-center px-2">No media selected</span>
          </div>
        )}

        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={() => setIsOpen(!isOpen)}
            className="btn-primary text-sm"
          >
            {value ? 'Change' : 'Select'} Media
          </button>
          {value && (
            <span className="text-xs text-secondary truncate max-w-[150px]">
              {selectedFile?.filename ?? value.split('/').pop()}
            </span>
          )}
        </div>
      </div>

      {/* Media Grid Picker */}
      {isOpen && (
        <div className="mt-4 p-4 border border-primary rounded-lg bg-surface">
          <div className="flex items-center justify-between gap-2 mb-4">
            {mediaTypeFilter === 'all' ? (
              <div className="flex gap-2">
                {(['all', 'image', 'video'] as const).map((type) => (
                  <button
                    key={type}
                    type="button"
                    onClick={() => setFilter(type)}
                    className={`px-3 py-1 text-sm rounded-md transition-colors ${
                      filter === type
                        ? 'bg-info text-white'
                        : 'bg-input text-secondary hover:bg-surface'
                    }`}
                  >
                    {type === 'all' ? 'All' : type === 'image' ? 'Images' : 'Videos'}
                  </button>
                ))}
              </div>
            ) : <span />}
            <input
              ref={uploadInput}
              type="file"
              accept={accept}
              className="hidden"
              data-testid="media-upload-input"
              onChange={(e) => {
                handleUpload(e.target.files?.[0]);
                e.target.value = '';
              }}
            />
            <button
              type="button"
              onClick={() => uploadInput.current?.click()}
              disabled={isUploading}
              className="btn-secondary text-sm disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {isUploading ? 'Uploading...' : 'Upload'}
            </button>
          </div>

          {isLoading ? (
            <div className="text-center py-8">
              <div className="inline-block animate-spin rounded-full h-6 w-6 border-b-2 border-info"></div>
              <p className="mt-2 text-sm text-secondary">Loading media files...</p>
            </div>
          ) : error ? (
            <div className="text-center py-8 text-danger">{error}</div>
          ) : filteredFiles.length === 0 ? (
            <div className="text-center py-8 text-secondary">
              No public {filter === 'all' ? 'media' : `${filter}s`} yet. Upload one, or make a file public in Files.
            </div>
          ) : (
            <div className="grid grid-cols-4 sm:grid-cols-5 md:grid-cols-6 gap-3 max-h-64 overflow-y-auto">
              {filteredFiles.map((file) => (
                <button
                  key={file.id}
                  type="button"
                  onClick={() => {
                    onChange(file.url, file.media_type);
                    setIsOpen(false);
                  }}
                  className={`relative aspect-square rounded-lg overflow-hidden border-2 transition-all ${
                    value === file.url
                      ? 'border-info ring-2 ring-info/30'
                      : 'border-primary hover:border-info'
                  }`}
                  title={file.filename}
                >
                  {file.media_type === 'video' ? (
                    <VideoThumb src={resolveUploadUrl(file.url) ?? file.url} />
                  ) : (
                    // eslint-disable-next-line @next/next/no-img-element -- served from the API origin
                    <img src={resolveUploadUrl(file.url)} alt={file.filename} className="w-full h-full object-cover" />
                  )}
                </button>
              ))}
            </div>
          )}

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              onClick={() => setIsOpen(false)}
              className="btn-cancel text-sm"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
