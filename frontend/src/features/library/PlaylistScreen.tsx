import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  DndContext,
  type DragEndEvent,
  PointerSensor,
  TouchSensor,
  closestCenter,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { useNavigate, useParams } from "react-router";
import { ChevronLeft, GripVertical, Play, Trash2 } from "lucide-react";
import { useToast } from "@/components/toastStore";
import { controller, toQueueItem } from "@/features/player/controller";
import { libraryApi, type PlaylistItem } from "./api";

export default function PlaylistScreen() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const onBack = () => navigate(-1);
  const qc = useQueryClient();
  const show = useToast((s) => s.show);
  const { data, isLoading } = useQuery({
    queryKey: ["playlist", id],
    queryFn: () => libraryApi.getPlaylist(id),
    enabled: !!id,
  });
  const [items, setItems] = useState<PlaylistItem[]>([]);
  useEffect(() => {
    if (data) setItems(data.items);
  }, [data]);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 250, tolerance: 8 } }),
  );

  function playAll(start: number) {
    const q = items
      .map((i) => toQueueItem(i.track))
      .filter((x): x is NonNullable<typeof x> => x !== null);
    if (q.length) controller.playQueue(q, start, "playlist");
  }

  async function onDragEnd(e: DragEndEvent) {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    const from = items.findIndex((i) => i.item_id === active.id);
    const to = items.findIndex((i) => i.item_id === over.id);
    if (from < 0 || to < 0) return;
    const next = arrayMove(items, from, to);
    setItems(next); // optimistic
    const afterId = to === 0 ? null : next[to - 1].item_id;
    try {
      await libraryApi.moveItem(id, String(active.id), afterId);
      void qc.invalidateQueries({ queryKey: ["playlist", id] });
    } catch {
      setItems(items); // rollback
      show("Couldn't reorder");
    }
  }

  async function remove(item: PlaylistItem, index: number) {
    const snapshot = items;
    setItems(items.filter((i) => i.item_id !== item.item_id));
    try {
      await libraryApi.removeItem(id, item.item_id);
    } catch {
      setItems(snapshot);
      show("Couldn't remove");
      return;
    }
    show("Removed from playlist", async () => {
      // Undo: re-add then move back to its original slot.
      try {
        const [readded] = await libraryApi.addItems(id, [item.track.id]);
        const afterId = index === 0 ? null : snapshot[index - 1].item_id;
        await libraryApi.moveItem(id, readded.item_id, afterId);
      } finally {
        void qc.invalidateQueries({ queryKey: ["playlist", id] });
      }
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <button onClick={onBack} className="flex items-center gap-1 text-sm text-text-secondary">
        <ChevronLeft size={18} /> Library
      </button>
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{data?.name ?? "Playlist"}</h1>
        <p className="text-sm text-text-secondary">{items.length} songs</p>
      </div>

      {isLoading && <p className="text-sm text-text-tertiary">Loading…</p>}
      {!isLoading && items.length === 0 && (
        <p className="py-10 text-center text-sm text-text-tertiary">This playlist is empty.</p>
      )}

      <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={onDragEnd}>
        <SortableContext
          items={items.map((i) => i.item_id)}
          strategy={verticalListSortingStrategy}
        >
          <ul className="flex flex-col">
            {items.map((item, i) => (
              <Row
                key={item.item_id}
                item={item}
                onPlay={() => playAll(i)}
                onRemove={() => remove(item, i)}
              />
            ))}
          </ul>
        </SortableContext>
      </DndContext>
    </div>
  );
}

function Row({
  item,
  onPlay,
  onRemove,
}: {
  item: PlaylistItem;
  onPlay: () => void;
  onRemove: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: item.item_id,
  });
  const style = { transform: CSS.Transform.toString(transform), transition };
  return (
    <li
      ref={setNodeRef}
      style={style}
      className={`flex items-center gap-2 rounded-row px-1 py-2 ${isDragging ? "bg-surface-2" : ""}`}
    >
      <button
        className="cursor-grab touch-none text-text-tertiary"
        aria-label="Drag to reorder"
        {...attributes}
        {...listeners}
      >
        <GripVertical size={18} />
      </button>
      <button onClick={onPlay} className="flex min-w-0 flex-1 items-center gap-3 text-left">
        <div className="size-10 shrink-0 overflow-hidden rounded-md bg-surface-3">
          {item.track.thumbnail && (
            <img src={item.track.thumbnail} alt="" className="size-full object-cover" />
          )}
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{item.track.title ?? "Unknown"}</p>
          <p className="truncate text-xs text-text-secondary">
            {(item.track.artists ?? []).join(", ")}
          </p>
        </div>
        <Play size={16} className="text-text-tertiary" />
      </button>
      <button onClick={onRemove} aria-label="Remove" className="px-1 text-text-tertiary">
        <Trash2 size={16} />
      </button>
    </li>
  );
}
