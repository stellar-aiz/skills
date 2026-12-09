#!/usr/bin/env ruby
# frozen_string_literal: true

# 配布ツリー（skills/**/*.md）を走査し、「配布先で解決できない参照」
# （非公開ホストの URL リテラル・他 repo の Issue/PR 番号らしき `#NNN`）を検出する。
# AGENTS.md「セキュリティと配布の注意事項」の運用チェック。
#
# 誤検知が既知の設計上のトレードオフとして残る（拒否ではなく警告に留める）:
# - インラインコード span（`` `...` ``）および fenced code block（``` ... ```）
#   内の `#NNN` は走査しない（色コードの例示・書式サンプルのプレースホルダが
#   ここに集中し、誤検知が支配的になるため）。散文中の `#NNN` は検出する。
#   URL チェックは行全体（インラインコード span・fence の中も含む）を見る
#   （内部 URL が fence 内に書かれた実例が過去にあったため、非対称にしている）。
#
# 常に exit 0（build を落とさない）。最終判断はレビューで行う。

REPO_ROOT = File.expand_path("..", __dir__)
skills_root = File.expand_path(
  ENV.fetch("SKILL_PORTABILITY_ROOT", File.join(REPO_ROOT, "skills"))
)
families = ENV.key?("SKILL_PORTABILITY_ROOT") ? ["*"] : %w[development engineering evaluation]
files = families.flat_map { |family| Dir.glob(File.join(skills_root, family, "**", "*.md")) }.sort

NUM_RE = /#[0-9]{3,}/
URL_RE = %r{https?://[^\s`)"'<>]+}
INLINE_CODE_RE = /`[^`]*`/
ALLOW_HOSTS = %w[localhost github.com json-schema.org w3.org x.com anthropic.com].freeze
ALLOW_HOST_SUFFIXES = %w[.localhost .github.io .anthropic.com].freeze

def host_ok?(url)
  match = url.match(%r{\Ahttps?://([^/:?#]*)})
  host = match ? match[1] : ""
  return true if host !~ /[A-Za-z0-9]/ # プレースホルダ（例: "http://..."）
  return true if ALLOW_HOSTS.include?(host)
  return true if ALLOW_HOST_SUFFIXES.any? { |suffix| host.end_with?(suffix) }

  false
end

warnings = []

files.each do |path|
  relative_path = path.delete_prefix("#{REPO_ROOT}/")
  in_fence = false

  File.readlines(path, encoding: "UTF-8").each_with_index do |line, index|
    line_no = index + 1
    fence_delim = line.strip.start_with?("```")
    prose = line.gsub(INLINE_CODE_RE, "")

    prose.scan(NUM_RE) do |match|
      next if in_fence

      warnings << "#{relative_path}:#{line_no}: 他 repo の Issue/PR 番号の可能性: #{match}"
    end

    line.scan(URL_RE) do |match|
      next if host_ok?(match)

      warnings << "#{relative_path}:#{line_no}: 配布先で解決できない可能性のある URL: #{match}"
    end

    in_fence = !in_fence if fence_delim
  end
end

if warnings.empty?
  puts "check-skill-portability: 警告 0 件（#{files.length} ファイルを走査）"
else
  warnings.each { |w| puts "警告: #{w}" }
  puts "check-skill-portability: 警告 #{warnings.length} 件（#{files.length} ファイルを走査）"
end

exit 0
