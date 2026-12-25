// Monochrome provider symbols are served locally. See public/providers/LICENSE.txt.
export const providers = [
  'OpenAI Codex',
  'Google Gemini',
  'Anthropic Claude',
  'Perplexity',
  'Grok',
  'Ollama',
]
export function ProviderMark({ name }: { name: string }) {
  const id = name.split(' ').pop()!.toLowerCase()
  return (
    <img
      className="provider-mark"
      alt=""
      loading="lazy"
      width="24"
      height="24"
      src={'/providers/' + (id === 'codex' ? 'openai' : id) + '.svg'}
    />
  )
}
