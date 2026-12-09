#!/usr/bin/env ruby
# frozen_string_literal: true

require "yaml"

MAX_BYTES = 160
REPO_ROOT = File.expand_path("..", __dir__)
skills_root = File.expand_path(
  ENV.fetch("SKILL_DESCRIPTION_ROOT", File.join(REPO_ROOT, "skills"))
)
families = ENV.key?("SKILL_DESCRIPTION_ROOT") ? ["*"] : %w[development engineering evaluation]
files = families.flat_map { |family| Dir.glob(File.join(skills_root, family, "*", "SKILL.md")) }.sort

if files.empty?
  warn "エラー: SKILL.md が見つかりません: #{skills_root}"
  exit 1
end

errors = []
total_bytes = 0

files.each do |path|
  relative_path = path.delete_prefix("#{REPO_ROOT}/")

  begin
    lines = File.readlines(path, encoding: "UTF-8")
    raise "frontmatterの開始区切りがありません" unless lines.first&.chomp == "---"

    closing_index = lines.drop(1).index { |line| line.chomp == "---" }
    raise "frontmatterの終了区切りがありません" unless closing_index

    frontmatter = lines[1, closing_index].join
    metadata = YAML.safe_load(
      frontmatter,
      permitted_classes: [],
      permitted_symbols: [],
      aliases: false
    )
    raise "frontmatterがmappingではありません" unless metadata.is_a?(Hash)

    name = metadata["name"]
    description = metadata["description"]
    raise "nameがありません" unless name.is_a?(String) && !name.strip.empty?
    unless description.is_a?(String) && !description.strip.empty?
      raise "descriptionがありません"
    end

    bytes = description.bytesize
    total_bytes += bytes
    puts format("%3d bytes  %-32s %s", bytes, name, relative_path)
    if bytes > MAX_BYTES
      errors << "#{relative_path}: descriptionは#{bytes} bytes（上限#{MAX_BYTES} bytes）"
    end
  rescue Psych::Exception, ArgumentError, RuntimeError => e
    errors << "#{relative_path}: #{e.message}"
  end
end

puts "集計: #{files.length}件 / 合計#{total_bytes} bytes / 上限#{MAX_BYTES} bytes/件"

unless errors.empty?
  warn errors.map { |error| "エラー: #{error}" }.join("\n")
  exit 1
end
