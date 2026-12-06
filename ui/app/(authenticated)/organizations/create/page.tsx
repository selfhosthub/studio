// ui/app/(authenticated)/organizations/create/page.tsx

"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { createOrganization, createAndInviteUser } from "@/shared/api";
import { useRegistrationSettings } from "@/entities/registration";
import { useUser } from "@/entities/user";
import { useRoleAccess } from "@/features/roles";
import { useToast } from "@/features/toast";

const USERNAME_PATTERN = '[A-Za-z0-9_-]+';
const USERNAME_MIN_LENGTH = 3;
const PASSWORD_MIN_LENGTH = 8;

/** First admin field rule the form breaks, or null when the admin fields are valid. */
function adminFieldError(admin: { email: string; username: string; password: string }, emailEnabled = false): string | null {
  if (!admin.email.trim()) return 'Admin email is required';
  if (!admin.username.trim()) return 'Admin username is required';
  if (admin.username.length < USERNAME_MIN_LENGTH) return `Admin username must be at least ${USERNAME_MIN_LENGTH} characters`;
  if (!new RegExp(`^${USERNAME_PATTERN}$`).test(admin.username)) {
    return 'Admin username may contain only letters, numbers, hyphens and underscores';
  }
  if (!admin.password.trim()) return emailEnabled ? null : 'Admin password is required';
  if (admin.password.length < PASSWORD_MIN_LENGTH) return `Admin password must be at least ${PASSWORD_MIN_LENGTH} characters`;
  return null;
}

export default function CreateOrganizationPage() {
  const { emailEnabled } = useRegistrationSettings();
  // Restrict access to super_admin only
  const { hasAccess, isLoading: authLoading } = useRoleAccess(['super_admin']);
  const router = useRouter();
  const { user } = useUser();
  const { toast } = useToast();
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdOrgId, setCreatedOrgId] = useState<string | null>(null);

  const [organizationForm, setOrganizationForm] = useState({
    name: '',
    description: '',
  });

  const [adminForm, setAdminForm] = useState({
    email: '',
    username: '',
    password: '',
    first_name: '',
    last_name: '',
  });

  const [createAdminUser, setCreateAdminUser] = useState(true);

  const handleOrgFieldChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    const { name, value } = e.target;
    setOrganizationForm({
      ...organizationForm,
      [name]: value,
    });
  };

  const handleAdminFieldChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setAdminForm({
      ...adminForm,
      [name]: value,
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    setError(null);

    let orgId = createdOrgId;
    try {
      // Validate required fields
      if (!organizationForm.name.trim()) {
        throw new Error('Organization name is required');
      }

      if (createAdminUser) {
        const adminError = adminFieldError(adminForm, emailEnabled);
        if (adminError) throw new Error(adminError);
      }

      // Create organization once; a retry after an admin failure reuses it
      if (!orgId) {
        const newOrg = await createOrganization({
          name: organizationForm.name,
          description: organizationForm.description || null,
        });
        orgId = newOrg.id;
        setCreatedOrgId(orgId);
      }

      // Create admin user if requested
      if (createAdminUser) {
        await createAndInviteUser(
          orgId,
          adminForm.email,
          adminForm.password,
          'admin',
          adminForm.username,
          adminForm.first_name || undefined,
          adminForm.last_name || undefined
        );
      }

      toast({ title: 'Organization created', description: 'Organization created successfully!', variant: 'success' });
      router.push(`/organizations/${orgId}`);
    } catch (err: unknown) {
      let errorMessage = 'Failed to create organization';
      if (err instanceof Error) {
        errorMessage = err.message;
      } else if (typeof err === 'string') {
        errorMessage = err;
      } else if (typeof err === 'object' && err !== null && 'detail' in err) {
        errorMessage = String((err as { detail: string }).detail);
      }

      setError(orgId ? `Organization created. The admin was not created: ${errorMessage}` : errorMessage);
      setCreating(false);
    }
  };

  const retryLabel = createAdminUser ? 'Create Admin' : 'Open Organization';
  const submitLabel = createdOrgId ? retryLabel : 'Create Organization';

  // Show loading state while checking access
  if (authLoading) {
    return (
      <>
        <div className="flex items-center justify-center h-64">
          <div className="text-muted">Loading...</div>
        </div>
      </>
    );
  }

  // Show access denied if user doesn't have permission
  if (!hasAccess) {
    return (
      <>
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <h2 className="text-xl font-semibold text-danger mb-2">Access Denied</h2>
            <p className="text-secondary">
              You do not have permission to create organizations. Only administrators can access this page.
            </p>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <div className="px-4 py-6 sm:px-6 lg:px-8 max-w-4xl mx-auto">
        <div className="mb-8">
          <h1 className="text-2xl font-semibold text-primary">
            Create Organization
          </h1>
          <p className="mt-2 text-sm text-secondary">
            Create a new organization and optionally add an admin user
          </p>
        </div>

        {error && (
          <div className="mb-6 alert alert-error">
            <div className="flex">
              <div className="flex-shrink-0">
                <svg className="h-5 w-5 text-danger" viewBox="0 0 20 20" fill="currentColor">
                  <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
                </svg>
              </div>
              <div className="ml-3">
                <p className="text-sm">{error}</p>
              </div>
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-8">
          {/* Organization Details Section */}
          <div className="card">
            <h2 className="text-lg font-medium text-primary mb-4">
              Details
            </h2>
            <div className="space-y-4">
              <div>
                <label htmlFor="name" className="form-label">
                  Organization Name *
                </label>
                <input
                  type="text"
                  id="name"
                  name="name"
                  required
                  disabled={!!createdOrgId}
                  value={organizationForm.name}
                  onChange={handleOrgFieldChange}
                  className="form-input"
                  placeholder="e.g., Acme Corporation"
                />
                <p className="form-helper">
                  The display name for your organization. A unique slug is generated from it.
                </p>
              </div>

              <div>
                <label htmlFor="description" className="form-label">
                  Notes
                </label>
                <textarea
                  id="description"
                  name="description"
                  rows={3}
                  disabled={!!createdOrgId}
                  value={organizationForm.description}
                  onChange={handleOrgFieldChange}
                  className="form-textarea"
                  placeholder="Internal notes about this organization..."
                />
              </div>
            </div>
          </div>

          {/* Admin User Section */}
          <div className="card">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-medium text-primary">
                Admin User (Optional)
              </h2>
              <label className="flex items-center space-x-2">
                <input
                  type="checkbox"
                  checked={createAdminUser}
                  onChange={(e) => setCreateAdminUser(e.target.checked)}
                  className="rounded border-primary text-info focus:ring-blue-500"
                />
                <span className="text-sm text-secondary">Create admin user</span>
              </label>
            </div>

            {createAdminUser && (
              <div className="space-y-4">
                <div className="alert alert-info">
                  <p className="text-sm">
                    Creating an admin user is recommended. Organizations need at least one admin to be functional.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label htmlFor="admin_email" className="form-label">
                      Email *
                    </label>
                    <input
                      type="email"
                      id="admin_email"
                      name="email"
                      required={createAdminUser}
                      value={adminForm.email}
                      onChange={handleAdminFieldChange}
                      className="form-input"
                      placeholder="admin@example.com"
                    />
                  </div>

                  <div>
                    <label htmlFor="admin_username" className="form-label">
                      Username *
                    </label>
                    <input
                      type="text"
                      id="admin_username"
                      name="username"
                      required={createAdminUser}
                      minLength={USERNAME_MIN_LENGTH}
                      pattern={USERNAME_PATTERN}
                      title="Letters, numbers, hyphens and underscores"
                      value={adminForm.username}
                      onChange={handleAdminFieldChange}
                      className="form-input"
                      placeholder="admin"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="admin_password" className="form-label">
                    {emailEnabled ? 'Password' : 'Password *'}
                  </label>
                  <input
                    type="password"
                    id="admin_password"
                    name="password"
                    required={createAdminUser && !emailEnabled}
                    minLength={PASSWORD_MIN_LENGTH}
                    value={adminForm.password}
                    onChange={handleAdminFieldChange}
                    className="form-input"
                    placeholder="Secure password"
                  />
                  <p className="form-helper">
                    {emailEnabled ? 'At least 8 characters. Leave empty to email the admin an invite to choose one.' : 'At least 8 characters'}
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label htmlFor="admin_first_name" className="form-label">
                      First Name
                    </label>
                    <input
                      type="text"
                      id="admin_first_name"
                      name="first_name"
                      value={adminForm.first_name}
                      onChange={handleAdminFieldChange}
                      className="form-input"
                      placeholder="Optional"
                    />
                  </div>

                  <div>
                    <label htmlFor="admin_last_name" className="form-label">
                      Last Name
                    </label>
                    <input
                      type="text"
                      id="admin_last_name"
                      name="last_name"
                      value={adminForm.last_name}
                      onChange={handleAdminFieldChange}
                      className="form-input"
                      placeholder="Optional"
                    />
                  </div>
                </div>
              </div>
            )}
          </div>

          {/* Form Actions */}
          <div className="flex items-center justify-end space-x-4">
            <button
              type="button"
              onClick={() => router.push('/organizations/list')}
              disabled={creating}
              className="btn-cancel"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating}
              className="btn-primary"
            >
              {creating ? 'Creating...' : submitLabel}
            </button>
          </div>
        </form>
      </div>
    </>
  );
}
