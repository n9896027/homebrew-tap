# typed: strict
# frozen_string_literal: true

require "minitest/autorun"
require "open3"
require "rbconfig"
require "json"

class CheckLivecheckCliTest < Minitest::Test
  def setup
    @input = File.read(File.join(__dir__, "fixtures/release.json"))
  end

  def assert_check(input, code, stdout, stderr)
    script = File.expand_path("../scripts/check_livecheck.rb", __dir__)
    output, error, status = Open3.capture3(RbConfig.ruby, script, stdin_data: input)
    assert_equal code, status.exitstatus
    assert_equal stdout, output
    assert_equal stderr, error
  end

  def test_candidate_prints_only_version_and_build
    assert_check @input, 0, "0.17.0,80\n", ""
  end

  def test_rejected_asset_reports_only_the_first_reason
    release = JSON.parse(@input)
    pkg = release.fetch("assets").first
    pkg["browser_download_url"] = "https://example.org/#{pkg.fetch("name")}"
    assert_check JSON.generate(release), 1, "", "livecheck: invalid pkg download URL\n"
    release["draft"] = true
    assert_check JSON.generate(release), 1, "", "livecheck: draft must be false\n"
  end

  def test_malformed_json_and_invalid_utf8
    ["", "{", "#{@input}{}", @input.sub("CleanNest", "\xFF")].each do |input|
      assert_check input, 2, "", "livecheck: invalid JSON\n"
    end
  end
end
