"use client";

import { usePathname } from "next/navigation";
import Header from "./Header";
import Sidebar from "./Sidebar";
import styles from "../app/layout.module.css";

export default function AppChrome({ children }: { children: React.ReactNode }) {
    const pathname = usePathname();

    if (pathname.startsWith("/guides")) {
        return children;
    }

    return (
        <div className={styles.layoutContainer}>
            <Sidebar />
            <div className={styles.mainWrapper}>
                <Header />
                <main className={styles.content}>{children}</main>
            </div>
        </div>
    );
}
