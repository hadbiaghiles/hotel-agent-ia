import { ChatPanel } from "@/components/ChatPanel";

export default function AgentPage() {
  return (
    <div className="space-y-6">
      <div className="animate-fade-up">
        <h1 className="font-serif text-3xl font-semibold tracking-tight text-[#2B2620]">Agent IA</h1>
        <p className="mt-2 text-[#8A7F70]">
          Discutez avec l&apos;agent IA de l&apos;hôtel. Il s&apos;appuie sur CopilotKit et relaie vos questions
          au backend agent via <code className="rounded bg-[#F6EEDC] px-1.5 py-0.5 text-xs text-[#8C6D2F]">/api/copilotkit</code>.
        </p>
      </div>
      <div className="animate-fade-up" style={{ animationDelay: "100ms" }}>
        <ChatPanel />
      </div>
    </div>
  );
}
