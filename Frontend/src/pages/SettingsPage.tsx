import { Moon, Sun, Bell, User } from "lucide-react";
import { Button } from "@/components/ui/button";

const SettingsPage = () => (
  <div className="space-y-6 max-w-2xl mx-auto">
    <div>
      <h1 className="text-2xl font-bold">Settings</h1>
      <p className="text-muted-foreground text-sm">Manage your account and preferences.</p>
    </div>

    <div className="glass-card rounded-2xl p-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <User className="h-5 w-5 text-muted-foreground" />
          <div>
            <p className="font-medium">Profile</p>
            <p className="text-sm text-muted-foreground">Vendor User</p>
          </div>
        </div>
        <Button variant="outline" size="sm">Edit</Button>
      </div>
      <div className="border-t border-border" />
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Bell className="h-5 w-5 text-muted-foreground" />
          <div>
            <p className="font-medium">Notifications</p>
            <p className="text-sm text-muted-foreground">Email alerts for insights</p>
          </div>
        </div>
        <Button variant="outline" size="sm">Configure</Button>
      </div>
      <div className="border-t border-border" />
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <Sun className="h-5 w-5 text-muted-foreground" />
          <div>
            <p className="font-medium">Appearance</p>
            <p className="text-sm text-muted-foreground">Light / Dark mode toggle in topbar</p>
          </div>
        </div>
      </div>
    </div>
  </div>
);

export default SettingsPage;
