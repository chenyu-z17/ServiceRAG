import type { ReactNode } from "react";
import {
  Modal,
  ModalBody,
  ModalContent,
  ModalFooter,
  ModalHeader,
} from "@heroui/react";
import { cn } from "@/lib/utils";

export type AppModalSize = "sm" | "md" | "lg" | "xl" | "2xl" | "3xl" | "4xl" | "5xl" | "full";

export interface AppModalProps {
  isOpen: boolean;
  onClose: () => void;
  title?: ReactNode;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  size?: AppModalSize;
  bodyClassName?: string;
  className?: string;
  hideCloseButton?: boolean;
  isDismissable?: boolean;
}

/** 统一的 HeroUI Modal 外观：浅色单色系、24px 圆角、细边框与中性阴影。 */
export function AppModal({
  isOpen,
  onClose,
  title,
  description,
  children,
  footer,
  size = "xl",
  bodyClassName,
  className,
  hideCloseButton = false,
  isDismissable = true,
}: AppModalProps) {
  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      size={size}
      scrollBehavior="inside"
      backdrop="blur"
      isDismissable={isDismissable}
      hideCloseButton={hideCloseButton}
      placement="center"
      classNames={{
        backdrop: "bg-ink/30 backdrop-blur-[3px]",
        wrapper: "items-center p-3 sm:p-6",
        base: cn(
          "max-h-[92dvh] overflow-hidden rounded-[24px] border border-line bg-panel text-ink shadow-lift outline-none",
          className,
        ),
        header: "flex-col items-start gap-0.5 px-5 pb-2 pt-5 text-left sm:px-6 sm:pt-6",
        body: cn("px-5 py-2 text-sm text-ink-2 sm:px-6", bodyClassName),
        footer:
          "flex flex-wrap items-center justify-end gap-2 border-t border-line bg-[#f7f7f4] px-5 py-3.5 sm:px-6",
        closeButton:
          "right-4 top-4 h-8 w-8 rounded-[10px] text-ink-muted hover:bg-soft hover:text-ink",
      }}
    >
      <ModalContent>
        {title ? (
          <ModalHeader>
            <div className="pr-9">
              <h2 className="text-[17px] font-semibold leading-6 tracking-[-0.025em] text-ink">
                {title}
              </h2>
              {description ? (
                <p className="mt-1 text-xs font-normal leading-5 text-ink-muted">{description}</p>
              ) : null}
            </div>
          </ModalHeader>
        ) : null}
        <ModalBody className={bodyClassName}>{children}</ModalBody>
        {footer ? <ModalFooter>{footer}</ModalFooter> : null}
      </ModalContent>
    </Modal>
  );
}
