"use client";
import Image, { type ImageProps } from "next/image";
import { useEffect, useState } from "react";
import { mvProductionAPI } from "@/utils/api/endpoints";

export function useMvReference(path: string | null) {
  const [image, setImage] = useState<{ path: string; url: string }>();
  const [version, reload] = useState(0);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    let objectURL = "";
    setImage(undefined);
    void mvProductionAPI
      .reference(path, controller.signal)
      .then((blob) => {
        if (controller.signal.aborted) return;
        objectURL = URL.createObjectURL(blob);
        setImage({ path, url: objectURL });
      })
      .catch(() => {
        if (!controller.signal.aborted) setImage({ path, url: "" });
      });
    return () => {
      controller.abort();
      if (objectURL) URL.revokeObjectURL(objectURL);
    };
  }, [path, version]);
  return {
    url: image?.path === path ? image?.url : undefined,
    retry: () => reload((v) => v + 1),
  };
}

export default function MvReferenceImage({ src, alt, ...props }: ImageProps) {
  const path = mvProductionAPI.isReference(src) ? src : null;
  const { url } = useMvReference(path);
  if (!path) return <Image src={src} alt={alt} {...props} />;
  if (url === undefined) return null;
  if (!url)
    return <span className="text-xs text-gray-500">{alt || "图片不可用"}</span>;
  return <Image src={url} alt={alt} {...props} unoptimized />;
}
