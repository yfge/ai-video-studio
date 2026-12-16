"use client";

import MvReferenceImage from "@/components/shared/MvReferenceImage";
import Link from "next/link";
import { useState } from "react";
import type { VirtualIP } from "@/utils/api/types";

const colors = [
  "from-violet-300 to-indigo-700",
  "from-teal-200 to-cyan-800",
  "from-amber-200 to-orange-800",
  "from-rose-200 to-fuchsia-800",
  "from-sky-200 to-slate-700",
];

export function CharacterPortrait({ ip }: { ip: VirtualIP }) {
  const [broken, setBroken] = useState<string>();
  const url = ip.default_avatar_url;
  return (
    <Link
      href={"/virtual-ip/" + ip.business_id}
      aria-label={"查看角色 " + ip.name}
      className={`group relative isolate grid aspect-[5/6] w-full place-items-center overflow-hidden rounded-xl bg-linear-to-br ${
        colors[ip.id % colors.length]
      }`}
    >
      {url && url !== broken ? (
        <MvReferenceImage
          src={url}
          alt=""
          unoptimized
          fill
          onError={() => setBroken(url)}
          className="object-cover object-[center_30%] motion-safe:transition-transform motion-safe:duration-300 group-hover:scale-105"
        />
      ) : (
        <span
          aria-hidden="true"
          className="text-5xl font-semibold text-white/75"
        >
          {ip.name.slice(0, 1)}
        </span>
      )}
      <span className="absolute inset-x-0 bottom-0 truncate bg-linear-to-t from-black/75 via-black/40 to-transparent px-3 pt-10 pb-3 text-base font-semibold text-white sm:px-4 sm:pb-4 sm:text-lg">
        {ip.name}
      </span>
    </Link>
  );
}
