#!/usr/bin/env ruby
# Render the exact APA and BibTeX blocks used by GitHub's Cite this repository sidebar.
require 'json'

# A client may isolate HOME even when the same account already installed cff.
# Use the current Ruby's per-user directory in this process only. Never expand
# an explicit gem environment or search in the project for dependencies.
def local_cff_path
  return if ENV.key?('GEM_PATH') || ENV.key?('GEM_HOME') || !defined?(Gem)
  return if Process.uid.zero? || Process.uid != Process.euid
  require 'etc'
  home = Etc.getpwuid(Process.uid).dir
  return unless home.start_with?('/') && home != Gem.user_home && File.realpath(home) == home
  dir = File.join(home, '.gem', RUBY_ENGINE, RbConfig::CONFIG.fetch('ruby_version'))
  return if Gem.path.include?(dir)
  files = [File.join(dir, 'specifications', 'cff-1.3.0.gemspec'),
           File.join(dir, 'gems', 'cff-1.3.0', 'lib', 'cff.rb')]
  files.each do |file|
    return unless File.file?(file) && File.realpath(file) == file
    path = file
    loop do
      stat = File.lstat(path)
      return unless stat.uid == Process.uid && (stat.mode & 0o022).zero?
      break if path == home
      path = File.dirname(path)
    end
  end
  dir
rescue SystemCallError, ArgumentError, KeyError, NotImplementedError, LoadError
  nil
end

begin
  begin
    require 'cff'
  rescue LoadError => missing
    dir = local_cff_path if missing.path == 'cff'
    raise unless dir
    Gem.use_paths(Gem.dir, Gem.path + [dir])
    gem 'cff', '= 1.3.0'
    require 'cff'
  end
rescue LoadError => e
  warn "ruby-cff unavailable: #{e.message}"
  exit 2
end
as_json = ARGV.first == '--json'
ARGV.shift if as_json
unless ARGV.length == 1
  warn 'Usage: ruby cite.rb [--json] CITATION.cff'
  exit 2
end
begin
  f = CFF::File.read(ARGV.first)
  f.validate!
  cff_version = Gem.loaded_specs.fetch('cff').version.to_s
  unless cff_version == '1.3.0'
    warn "ruby-cff 1.3.0 required, found #{cff_version}"
    exit 2
  end
  apa = f.citation(:apalike).chomp
  bib = f.citation(:bibtex).chomp
  if as_json
    puts JSON.generate(apa: apa, bibtex: bib, version: f.version.to_s,
                       date: f.date_released.to_s, ruby_cff: cff_version)
  else
    puts apa, '===BIBTEX===', bib
  end
rescue StandardError => e
  warn "#{e.class}: #{e.message}"
  exit 1
end
