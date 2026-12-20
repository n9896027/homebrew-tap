# typed: strict
# frozen_string_literal: true

require "minitest/autorun"
require_relative "../scripts/check_livecheck"

class CleanNestLivecheckTest < Minitest::Test
  def setup
    @check = CleanNestLivecheck.new
    @release = JSON.parse(File.read(File.join(__dir__, "fixtures/release.json")))
    @assets = @release.fetch("assets")
    @pkg = @assets.first
  end

  def assert_accepted
    assert_equal ["0.17.0,80"], @check.versions(@release)
    assert_equal ["0.17.0,80"], @check.versions(@release) { |reason| flunk reason }
  end

  def assert_rejected(reason, release = @release)
    assert_equal [], @check.versions(release)
    reasons = []
    assert_equal [], @check.versions(release) { |message| reasons << message }
    assert_equal [reason], reasons
  end

  def test_one_package_with_zip_and_checksums
    assert_accepted
  end

  def test_no_package
    @assets.delete(@pkg)
    assert_rejected "expected one pkg, got 0"
  end

  def test_multiple_packages_even_if_one_has_wrong_case_or_is_unfinished
    @assets << @pkg.merge("name" => "CleanNest-0.17.0-81.pkg")
    assert_rejected "expected one pkg, got 2"
    @assets[-1] = { "name" => "other.PKG", "state" => "starter" }
    assert_rejected "expected one pkg, got 2"
  end

  def test_upload_transition
    @pkg.delete("state")
    assert_rejected "state must be uploaded"
    %w[starter uploading].each do |state|
      @pkg["state"] = state
      assert_rejected "state must be uploaded"
    end
    @pkg["state"] = "uploaded"
    assert_accepted
  end

  def test_only_explicit_false_flags_permit_release
    invalid_flags = [nil, "false", 0, true]
    %w[draft prerelease].each do |flag|
      @release.delete(flag)
      assert_rejected "#{flag} must be false"
      invalid_flags.each do |value|
        @release[flag] = value
        assert_rejected "#{flag} must be false"
      end
      @release[flag] = false
      assert_accepted
    end
  end

  def test_missing_digest
    @pkg.delete("digest")
    assert_rejected "missing digest"
    @pkg["digest"] = nil
    assert_rejected "missing digest"
  end

  def test_digest_case_length_alphabet_and_anchors
    digest = @pkg.fetch("digest")
    [digest.sub("sha256", "SHA256"), digest.sub("abcdef", "ABCDEF"),
     digest.chop, "#{digest}0", "#{digest}\n", digest.sub("0", "g"), ""].each do |invalid|
      @pkg["digest"] = invalid
      assert_rejected "invalid lowercase sha256 digest"
    end
  end

  def test_filename_must_match_download_template_exactly
    %W[cleannest-0.17.0-80.pkg CleanNest-0.17.0-80.PKG CleanNest-v0.17.0-80.pkg
       CleanNest_0.17.0_80.pkg CleanNest.0.17.0.80.pkg CleanNest-0.17-80.pkg
       CleanNest-0.17.0.1-80.pkg CleanNest-0.17.0-arm64.pkg
       dir/CleanNest-0.17.0-80.pkg prefix\nCleanNest-0.17.0-80.pkg].each do |name|
      @pkg["name"] = name
      assert_rejected "invalid pkg filename"
    end
  end

  def test_tag_mismatch
    @release.delete("tag_name")
    assert_rejected "tag mismatch"
    %w[v0.16.0 0.17.0 V0.17.0].each do |tag|
      @release["tag_name"] = tag
      assert_rejected "tag mismatch"
    end
  end

  def test_malformed_release_or_asset_list
    assert_rejected "expected release object", []
    [nil, {}, [@pkg, nil], [@pkg, "other.pkg"]].each do |assets|
      assert_rejected "invalid assets", @release.merge("assets" => assets)
    end
  end
end
