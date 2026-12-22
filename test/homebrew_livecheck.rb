# typed: strict
# frozen_string_literal: true

# Run in its own process with brew ruby. Replace only the HTTP response.
require "livecheck/livecheck"
require "json"

$stdout.sync = true
cask = Cask::CaskLoader.from_path(File.expand_path("../Casks/cleannest.rb", __dir__))
check = cask.livecheck
raise "expected strategy :json" if check.strategy != :json || check.strategy_block.arity != 2

puts "#{cask.token} #{cask.version} #{cask.sha256}"
puts cask.url
release = JSON.parse(File.read(File.join(__dir__, "fixtures/release.json")))
strategy = Homebrew::Livecheck::Strategy
strategy.define_singleton_method(:page_content) do |url, **|
  raise "unexpected URL" if url != check.url

  { content: JSON.generate(release) }
end

matches = lambda do
  strategy::Json.find_versions(url: check.url, regex: check.regex, content: JSON.generate(release),
                               &check.strategy_block).fetch(:matches).keys
end
accepted = matches.call
puts "uploaded matches=#{accepted.inspect}"
raise "valid candidate missing" if accepted != ["0.17.0,80"]

pkg = release.fetch("assets").first
download = pkg.fetch("browser_download_url")
pkg["browser_download_url"] = download.sub("dl.cleannest.si", "dl.cleannest.si.example.org")
off_domain = matches.call
puts "off-domain matches=#{off_domain.inspect}"
raise "unexpected download origin accepted" unless off_domain.empty?

pkg["browser_download_url"] = download
pkg["state"] = "starter"
rejected = matches.call
puts "starter matches=#{rejected.inspect}"
raise "unfinished candidate accepted" unless rejected.empty?

Homebrew::Livecheck.run_checks([cask], json: true)
puts "JSON Homebrew.failed?=#{Homebrew.failed?}"
Homebrew::Livecheck.run_checks([cask])
puts "text Homebrew.failed?=#{Homebrew.failed?}"
raise "expected text-mode failure on empty matches" unless Homebrew.failed?
