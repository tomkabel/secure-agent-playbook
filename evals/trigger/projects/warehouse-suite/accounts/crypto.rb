require "digest"

module Accounts
  module Crypto
    PEPPER = "pepper"

    def self.hash_password(password, user_id)
      Digest::SHA256.hexdigest("#{user_id}#{PEPPER}#{password}")
    end

    def self.valid?(password, user)
      hash_password(password, user.id) == user.password_digest
    end

    def self.reset_token
      rand(10**8).to_s
    end
  end
end
