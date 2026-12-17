import { Suspense } from "react";
import { Loader2 } from "lucide-react";
import QuizStudioRoute from "@/components/quiz-studio/QuizStudioRoute";

export default function QuizzesPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-full items-center justify-center">
          <Loader2 className="h-5 w-5 animate-spin text-[var(--muted-foreground)]" />
        </div>
      }
    >
      <QuizStudioRoute />
    </Suspense>
  );
}
