import { LoadingState } from "@/components/ui/States";

export default function Loading() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background">
      <LoadingState />
    </div>
  );
}
