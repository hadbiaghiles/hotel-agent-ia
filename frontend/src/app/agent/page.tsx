import { ChatPanel } from "@/components/ChatPanel";

export default function AgentPage() {
  return (
    <div className="space-y-6">
      <div className="animate-fade-up">
        <h1 className="text-3xl font-bold tracking-tight text-white">Agent IA</h1>
        <p className="mt-2 text-slate-400">
          Discutez avec l&apos;agent IA de l&apos;hôtel. Il s&apos;appuie sur CopilotKit et relaie vos questions
          au backend agent via <code className="rounded bg-white/10 px-1.5 py-0.5 text-xs">/api/copilotkit</code>.
        </p>
      </div>
      <div className="animate-fade-up" style={{ animationDelay: "100ms" }}>
        <ChatPanel />
      </div>
    </div>
  );
}
