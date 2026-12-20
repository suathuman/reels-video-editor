import { Img } from "remotion";

export const BrandMark: React.FC<{ src?: string }> = ({ src }) => {
  if (!src) {
    return null;
  }

  return (
    <Img
      src={src}
      style={{
        position: "absolute",
        bottom: 48,
        right: 32,
        width: 96,
        height: 96,
        opacity: 0.85,
      }}
    />
  );
};
