---
domain: frontend
paths: "**/*.{js,jsx,ts,tsx}"
---

# antd
- Flag new uses of APIs that antd v4 or v5 removed, or that v6 deprecates (removed in v7). Use the replacement. Flag only new or changed lines.
- If a deprecated API is unavoidable, require a comment that says why.
- Removed in v5:
  - `PageHeader` (including `extra`): use a plain header (`Flex`, `Typography.Title`, `Space`) or `PageHeader` from `@ant-design/pro-components`.
  - `Comment`: use `@ant-design/compatible` or build it.
  - `Tag` `visible`: render the `Tag` conditionally.
  - `LocaleProvider`: use `ConfigProvider` `locale`.
  - `message.warn`: use `message.warning`.
  - `moment` in `DatePicker` and `Calendar`: use `dayjs`.
  - Less variables and `modifyVars`: use `ConfigProvider` `theme.token`.
- Open state: `visible` / `onVisibleChange` / `afterVisibleChange` on `Modal`, `Drawer`, `Tooltip`, `Popover`, `Dropdown`, `Image`: use `open` / `onOpenChange` / `afterOpenChange`. For `Select`-like components use `onOpenChange` instead of `onDropdownVisibleChange`.
- Children-as-config: use `items` / `options` instead of `Menu.Item`, `Tabs.TabPane`, `Collapse.Panel`, `Steps.Step`, `Breadcrumb.Item`, `Timeline.Item`, `Mentions.Option`, `Anchor` / `Descriptions` / `Menu` children, `AutoComplete` `dataSource`.
- Compact groups: use `Space.Compact` instead of `Input.Group`, `Button.Group`, `Dropdown.Button`, and `InputNumber` `addonBefore` / `addonAfter`.
- `BackTop`: use `FloatButton.BackTop`. `Statistic.Countdown`: use `Statistic.Timer type="countdown"`.
- Popup and style props: use `classNames` / `styles` instead of one-off props.
  - `dropdownClassName` / `popupClassName` / `dropdownStyle` / `popupStyle` on `Select`, `AutoComplete`, `Cascader`, `TreeSelect`, `DatePicker`: use `classNames.popup.root` / `styles.popup.root`.
  - `dropdownRender`: use `popupRender`. `dropdownMatchSelectWidth`: use `popupMatchSelectWidth`.
  - `bodyStyle`, `headStyle`, `maskStyle`, `headerStyle`, `labelStyle`, `valueStyle`, `imageStyle` and similar on `Modal`, `Drawer`, `Card`, `Descriptions`, `Statistic`, `Empty`: use `styles.body`, `styles.header`, `styles.mask` and so on.
  - `Tooltip` / `Dropdown` `overlayClassName` / `overlayStyle`: use `classNames.root` / `styles.root`.
  - `Dropdown` `overlay`: use `menu={{ items }}`.
- `bordered` on `Card`, `Input`, `InputNumber`, `Select`, `Cascader`, `TreeSelect`, `DatePicker`, `Tag`: use `variant`.
- Renamed `position` / `direction` props: `Space` / `Space.Compact` / `Steps` / `Splitter` `direction` or `layout` become `orientation`. `Tabs` `tabPosition` becomes `tabPlacement`. `Button` `iconPosition` becomes `iconPlacement`. `Collapse` `expandIconPosition` becomes `expandIconPlacement`. `Carousel` `dotPosition` becomes `dotPlacement`. `Table` `pagination.position` becomes `pagination.placement`. `Space` `split` becomes `separator`.
- `destroyOnClose`, `destroyInactivePanel`, `destroyInactiveTabPane`, `destroyPopupOnHide`, `destroyTooltipOnHide`: use `destroyOnHidden`.
- `Modal` / `Drawer` `maskClosable`: use `mask.closable`. `Drawer` `width` / `height`: use `size`.
- `Alert` and `Notification` `message`: use `title`. `Alert` `closeText`: use `closable`. `Notification` `btn`: use `actions`.
- `Slider` `tooltipVisible`, `tipFormatter`, `onAfterChange`: use `tooltip.open`, `tooltip.formatter`, `onChangeComplete`.
- `Table` `filterDropdownOpen` / `onFilterDropdownOpenChange`: use `filterDropdownProps.open` / `filterDropdownProps.onOpenChange`.
- `size="default"` on `Avatar`, `Badge`, `Spin`, `Steps`: use `size="medium"`.
- Prefer `App.useApp()` (or `useNotification`) over static `message`, `notification` and `Modal.confirm` calls, so they follow the theme and context.
